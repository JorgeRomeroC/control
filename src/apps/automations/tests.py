from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from src.apps.companies.models import Company
from src.apps.automations.models import AutomationJob, DataSource, EventLog
from src.apps.automations.services import execute_automation_job
from src.apps.automations.tasks import execute_automation_job_task
from src.apps.organizations.models import Organization, OrganizationMembership


class AutomationModelsTests(TestCase):
    def setUp(self):
        """Prepara una organización y una fuente base para las pruebas de modelo."""
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="operador_jobs",
            email="operador@example.com",
            password="ClaveSegura123!",
        )
        self.organization = Organization.objects.create(
            name="Organización Operativa",
            slug="organizacion-operativa",
        )
        self.data_source = DataSource.objects.create(
            organization=self.organization,
            name="Equifax Mock",
            source_type=DataSource.SourceType.MOCK,
            requires_login=True,
            uses_cookies=True,
        )
        self.company = Company.objects.create(
            organization=self.organization,
            rut="76.000.000-1",
            razon_social="Empresa Demo Uno SpA",
        )

    def test_automation_job_duration_seconds_uses_started_and_finished_timestamps(self):
        """Verifica que la duración se calcule usando inicio y término del job."""
        job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.data_source,
            job_type=AutomationJob.JobType.SCRAPE,
            status=AutomationJob.Status.DONE,
            started_at=timezone.now() - timezone.timedelta(seconds=12),
            finished_at=timezone.now(),
            triggered_by=self.user,
        )

        self.assertGreaterEqual(job.duration_seconds, 12)

    def test_event_log_keeps_metadata_and_relationships(self):
        """Asegura que un evento conserve metadata y relación con su job."""
        job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.data_source,
            triggered_by=self.user,
        )
        event = EventLog.objects.create(
            organization=self.organization,
            job=job,
            event_type=EventLog.EventType.CACHE_HIT,
            message="Respuesta servida desde caché operativa.",
            metadata_json={"ttl_seconds": 300},
        )

        self.assertEqual(event.metadata_json["ttl_seconds"], 300)
        self.assertEqual(event.job, job)


class SeedDemoAutomationsCommandTests(TestCase):
    def setUp(self):
        """Crea datos mínimos para validar el seed de automatizaciones."""
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="admin.andes",
            email="admin.andes@example.com",
            password="ClaveSegura123!",
        )
        self.organization = Organization.objects.create(
            name="Andes Factor",
            slug="andes-factor",
        )
        self.other_organization = Organization.objects.create(
            name="Boreal Finanzas",
            slug="boreal-finanzas",
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization,
            role=OrganizationMembership.Role.ADMIN,
            is_default=True,
        )

    def test_seed_demo_automations_creates_sources_jobs_and_events_for_active_organizations(
        self,
    ):
        """Confirma que el comando genere relaciones completas por organización."""
        call_command("seed_demo_automations", stdout=StringIO())

        self.assertEqual(
            DataSource.objects.filter(organization=self.organization).count(),
            5,
        )
        self.assertEqual(
            AutomationJob.objects.filter(organization=self.organization).count(),
            7,
        )
        self.assertEqual(
            EventLog.objects.filter(organization=self.organization).count(),
            18,
        )
        self.assertEqual(
            AutomationJob.objects.filter(organization=self.organization)
            .exclude(triggered_by=self.user)
            .count(),
            0,
        )
        self.assertTrue(
            DataSource.objects.filter(
                organization=self.organization,
                name="SII",
            ).exists()
        )
        self.assertTrue(
            DataSource.objects.filter(
                organization=self.organization,
                name="TGR",
            ).exists()
        )

    def test_seed_demo_automations_can_limit_generation_to_one_organization(self):
        """Valida que el comando pueda restringirse a un solo tenant por slug."""
        call_command(
            "seed_demo_automations",
            organization_slug="andes-factor",
            stdout=StringIO(),
        )

        self.assertTrue(
            DataSource.objects.filter(organization=self.organization).exists()
        )
        self.assertFalse(
            DataSource.objects.filter(organization=self.other_organization).exists()
        )


class AutomationExecutionServicesTests(TestCase):
    def setUp(self):
        """Prepara jobs demo para validar ejecución y encolado del módulo."""
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="worker.demo",
            email="worker.demo@example.com",
            password="ClaveSegura123!",
        )
        self.organization = Organization.objects.create(
            name="Organización Worker",
            slug="organizacion-worker",
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization,
            role=OrganizationMembership.Role.ADMIN,
            is_default=True,
        )
        self.mock_source = DataSource.objects.create(
            organization=self.organization,
            name="Experian Mock",
            source_type=DataSource.SourceType.MOCK,
            requires_login=True,
            supports_cache=True,
            block_risk_level=DataSource.BlockRiskLevel.MEDIUM,
        )
        self.judicial_source = DataSource.objects.create(
            organization=self.organization,
            name="Poder Judicial Demo",
            source_type=DataSource.SourceType.JUDICIAL,
            requires_login=False,
            supports_cache=False,
            block_risk_level=DataSource.BlockRiskLevel.HIGH,
        )
        self.company = Company.objects.create(
            organization=self.organization,
            rut="76.000.000-2",
            razon_social="Empresa Worker Demo SpA",
        )

    def test_execute_automation_job_marks_extract_job_as_done(self):
        """Comprueba que un job de extracción termine con estado exitoso."""
        job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.mock_source,
            job_type=AutomationJob.JobType.EXTRACT,
            status=AutomationJob.Status.PENDING,
            triggered_by=self.user,
        )

        execute_automation_job(job.id)
        job.refresh_from_db()

        self.assertEqual(job.status, AutomationJob.Status.DONE)
        self.assertTrue(
            job.event_logs.filter(event_type=EventLog.EventType.SUCCESS).exists()
        )

    def test_execute_automation_job_blocks_high_risk_scrape_job(self):
        """Verifica que un scraping de alto riesgo termine bloqueado."""
        job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.judicial_source,
            job_type=AutomationJob.JobType.SCRAPE,
            status=AutomationJob.Status.PENDING,
            triggered_by=self.user,
        )

        execute_automation_job(job.id)
        job.refresh_from_db()

        self.assertEqual(job.status, AutomationJob.Status.BLOCKED)
        self.assertTrue(
            job.event_logs.filter(
                event_type=EventLog.EventType.CAPTCHA_DETECTED
            ).exists()
        )

    @override_settings(
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    )
    def test_enqueue_automation_jobs_command_dispatches_pending_jobs(self):
        """Asegura que el comando de cola ejecute jobs pendientes en modo eager."""
        pending_job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.mock_source,
            job_type=AutomationJob.JobType.EXTRACT,
            status=AutomationJob.Status.PENDING,
            triggered_by=self.user,
        )
        retry_job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.mock_source,
            job_type=AutomationJob.JobType.VALIDATE,
            status=AutomationJob.Status.RETRY,
            attempts=1,
            max_attempts=3,
            triggered_by=self.user,
        )

        output = StringIO()
        call_command(
            "enqueue_automation_jobs",
            organization_slug=self.organization.slug,
            stdout=output,
        )
        pending_job.refresh_from_db()
        retry_job.refresh_from_db()

        self.assertIn("Jobs encolados: 2", output.getvalue())
        self.assertEqual(pending_job.status, AutomationJob.Status.DONE)
        self.assertEqual(retry_job.status, AutomationJob.Status.RETRY)

    @override_settings(
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    )
    def test_execute_automation_job_task_runs_through_celery_wrapper(self):
        """Valida que la tarea Celery invoque la ejecución del servicio."""
        job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.mock_source,
            job_type=AutomationJob.JobType.EXTRACT,
            status=AutomationJob.Status.PENDING,
            triggered_by=self.user,
        )

        execute_automation_job_task.delay(job.id)
        job.refresh_from_db()

        self.assertEqual(job.status, AutomationJob.Status.DONE)


class AutomationsInterfaceTests(TestCase):
    def setUp(self):
        """Prepara un usuario autenticado con jobs visibles en la interfaz."""
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="ui.automations",
            email="ui.automations@example.com",
            password="ClaveSegura123!",
        )
        self.organization = Organization.objects.create(
            name="Organización UI",
            slug="organizacion-ui",
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization,
            role=OrganizationMembership.Role.ADMIN,
            is_default=True,
        )
        self.data_source = DataSource.objects.create(
            organization=self.organization,
            name="Fuente UI",
            source_type=DataSource.SourceType.MOCK,
            supports_cache=True,
        )
        self.company = Company.objects.create(
            organization=self.organization,
            rut="76.000.000-3",
            razon_social="Empresa UI Demo SpA",
        )

    def test_automations_page_renders_checkbox_for_queueable_jobs(self):
        """Muestra checkbox solo para jobs que pueden entrar a la cola."""
        AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.data_source,
            status=AutomationJob.Status.PENDING,
            triggered_by=self.user,
        )
        AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.data_source,
            status=AutomationJob.Status.DONE,
            triggered_by=self.user,
        )

        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard_automations"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="selected_jobs"', count=1)
        self.assertContains(response, "Procesar pendientes")

    @override_settings(
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    )
    def test_automations_page_can_enqueue_selected_jobs(self):
        """Encola desde UI los jobs seleccionados mediante checkbox."""
        pending_job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.data_source,
            status=AutomationJob.Status.PENDING,
            job_type=AutomationJob.JobType.EXTRACT,
            triggered_by=self.user,
        )

        self.client.force_login(self.user)
        response = self.client.post(
            reverse("dashboard_automations"),
            {
                "action": "enqueue_selected",
                "selected_jobs": [str(pending_job.id)],
            },
            follow=True,
        )
        pending_job.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(pending_job.status, AutomationJob.Status.DONE)
        self.assertContains(
            response,
            "1 job(s) seleccionados fueron enviados a la cola.",
        )

    @override_settings(
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    )
    def test_automations_page_can_enqueue_all_pending_jobs(self):
        """Procesa desde UI todos los jobs pendientes o en retry del tenant."""
        pending_job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.data_source,
            status=AutomationJob.Status.PENDING,
            job_type=AutomationJob.JobType.EXTRACT,
            triggered_by=self.user,
        )
        retry_job = AutomationJob.objects.create(
            organization=self.organization,
            company=self.company,
            data_source=self.data_source,
            status=AutomationJob.Status.RETRY,
            job_type=AutomationJob.JobType.VALIDATE,
            attempts=1,
            max_attempts=3,
            triggered_by=self.user,
        )

        self.client.force_login(self.user)
        response = self.client.post(
            reverse("dashboard_automations"),
            {"action": "enqueue_pending"},
            follow=True,
        )
        pending_job.refresh_from_db()
        retry_job.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(pending_job.status, AutomationJob.Status.DONE)
        self.assertEqual(retry_job.status, AutomationJob.Status.RETRY)
        self.assertContains(
            response,
            "2 job(s) pendientes o en retry fueron enviados a la cola.",
        )

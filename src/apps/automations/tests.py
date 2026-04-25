from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from src.apps.automations.models import AutomationJob, DataSource, EventLog
from src.apps.organizations.models import Organization, OrganizationMembership


class AutomationModelsTests(TestCase):
    def setUp(self):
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

    def test_automation_job_duration_seconds_uses_started_and_finished_timestamps(self):
        job = AutomationJob.objects.create(
            organization=self.organization,
            data_source=self.data_source,
            job_type=AutomationJob.JobType.SCRAPE,
            status=AutomationJob.Status.DONE,
            started_at=timezone.now() - timezone.timedelta(seconds=12),
            finished_at=timezone.now(),
            triggered_by=self.user,
        )

        self.assertGreaterEqual(job.duration_seconds, 12)

    def test_event_log_keeps_metadata_and_relationships(self):
        job = AutomationJob.objects.create(
            organization=self.organization,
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
        call_command("seed_demo_automations", stdout=StringIO())

        self.assertEqual(
            DataSource.objects.filter(organization=self.organization).count(),
            3,
        )
        self.assertEqual(
            AutomationJob.objects.filter(organization=self.organization).count(),
            5,
        )
        self.assertEqual(
            EventLog.objects.filter(organization=self.organization).count(),
            12,
        )
        self.assertEqual(
            AutomationJob.objects.filter(organization=self.organization)
            .exclude(triggered_by=self.user)
            .count(),
            0,
        )

    def test_seed_demo_automations_can_limit_generation_to_one_organization(self):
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

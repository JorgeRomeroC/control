from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from src.apps.automations.models import AutomationJob, DataSource, EventLog
from src.apps.organizations.models import Organization
from src.apps.organizations.services import get_default_active_user_for_organization

DATA_SOURCES = [
    {
        "name": "SII",
        "source_type": DataSource.SourceType.TAX,
        "requires_login": True,
        "uses_cookies": True,
        "supports_cache": False,
        "block_risk_level": DataSource.BlockRiskLevel.MEDIUM,
    },
    {
        "name": "TGR",
        "source_type": DataSource.SourceType.TAX,
        "requires_login": True,
        "uses_cookies": True,
        "supports_cache": True,
        "block_risk_level": DataSource.BlockRiskLevel.MEDIUM,
    },
    {
        "name": "Equifax Mock",
        "source_type": DataSource.SourceType.MOCK,
        "requires_login": True,
        "uses_cookies": True,
        "supports_cache": True,
        "block_risk_level": DataSource.BlockRiskLevel.LOW,
    },
    {
        "name": "Experian Mock",
        "source_type": DataSource.SourceType.MOCK,
        "requires_login": True,
        "uses_cookies": True,
        "supports_cache": True,
        "block_risk_level": DataSource.BlockRiskLevel.MEDIUM,
    },
    {
        "name": "Poder Judicial Demo",
        "source_type": DataSource.SourceType.JUDICIAL,
        "requires_login": False,
        "uses_cookies": False,
        "supports_cache": True,
        "block_risk_level": DataSource.BlockRiskLevel.HIGH,
    },
]

JOB_BLUEPRINTS = [
    {
        "slug": "sii-tax-status-ok",
        "source_name": "SII",
        "job_type": AutomationJob.JobType.VALIDATE,
        "status": AutomationJob.Status.DONE,
        "priority": AutomationJob.Priority.HIGH,
        "attempts": 1,
        "max_attempts": 3,
        "start_offset_minutes": 110,
        "duration_minutes": 4,
        "error_message": "",
        "events": [
            (
                EventLog.EventType.STARTED,
                "Inicio de validación tributaria en SII.",
                {"channel": "dashboard"},
            ),
            (
                EventLog.EventType.LOGIN,
                "Sesión tributaria autenticada correctamente.",
                {"source": "SII"},
            ),
            (
                EventLog.EventType.SUCCESS,
                "Validación tributaria completada sin observaciones.",
                {"tax_status": "vigente"},
            ),
        ],
    },
    {
        "slug": "tgr-debt-cache-hit",
        "source_name": "TGR",
        "job_type": AutomationJob.JobType.EXTRACT,
        "status": AutomationJob.Status.DONE,
        "priority": AutomationJob.Priority.NORMAL,
        "attempts": 1,
        "max_attempts": 2,
        "start_offset_minutes": 95,
        "duration_minutes": 3,
        "error_message": "",
        "events": [
            (
                EventLog.EventType.STARTED,
                "Inicio de consulta de deuda fiscal en TGR.",
                {"channel": "dashboard"},
            ),
            (
                EventLog.EventType.CACHE_HIT,
                "Respuesta de TGR servida desde caché operativa.",
                {"ttl_seconds": 180},
            ),
            (
                EventLog.EventType.SUCCESS,
                "Consulta de deuda fiscal completada.",
                {"debt_found": False},
            ),
        ],
    },
    {
        "slug": "equifax-sync-ok",
        "source_name": "Equifax Mock",
        "job_type": AutomationJob.JobType.SYNC,
        "status": AutomationJob.Status.DONE,
        "priority": AutomationJob.Priority.HIGH,
        "attempts": 1,
        "max_attempts": 3,
        "start_offset_minutes": 80,
        "duration_minutes": 5,
        "error_message": "",
        "events": [
            (
                EventLog.EventType.STARTED,
                "Inicio de sincronización de riesgo comercial.",
                {"channel": "dashboard"},
            ),
            (
                EventLog.EventType.LOGIN,
                "Sesión autenticada correctamente en la fuente.",
                {"session_reused": True},
            ),
            (
                EventLog.EventType.SUCCESS,
                "Sincronización completada con respuesta consolidada.",
                {"records": 3},
            ),
        ],
    },
    {
        "slug": "experian-cache-hit",
        "source_name": "Experian Mock",
        "job_type": AutomationJob.JobType.EXTRACT,
        "status": AutomationJob.Status.DONE,
        "priority": AutomationJob.Priority.NORMAL,
        "attempts": 1,
        "max_attempts": 2,
        "start_offset_minutes": 55,
        "duration_minutes": 2,
        "error_message": "",
        "events": [
            (
                EventLog.EventType.STARTED,
                "Inicio de extracción de score comercial.",
                {"channel": "dashboard"},
            ),
            (
                EventLog.EventType.CACHE_HIT,
                "Respuesta reutilizada desde caché operativa.",
                {"ttl_seconds": 300},
            ),
            (
                EventLog.EventType.SUCCESS,
                "Extracción completada con score disponible.",
                {"risk_score": 82},
            ),
        ],
    },
    {
        "slug": "judicial-retry",
        "source_name": "Poder Judicial Demo",
        "job_type": AutomationJob.JobType.SCRAPE,
        "status": AutomationJob.Status.RETRY,
        "priority": AutomationJob.Priority.HIGH,
        "attempts": 2,
        "max_attempts": 4,
        "start_offset_minutes": 35,
        "duration_minutes": None,
        "error_message": "Timeout de lectura en fuente judicial.",
        "events": [
            (
                EventLog.EventType.STARTED,
                "Inicio de consulta judicial.",
                {"channel": "dashboard"},
            ),
            (
                EventLog.EventType.RETRY_SCHEDULED,
                "Reintento programado por timeout de lectura.",
                {"backoff_seconds": 120},
            ),
        ],
    },
    {
        "slug": "judicial-blocked",
        "source_name": "Poder Judicial Demo",
        "job_type": AutomationJob.JobType.SCRAPE,
        "status": AutomationJob.Status.BLOCKED,
        "priority": AutomationJob.Priority.URGENT,
        "attempts": 3,
        "max_attempts": 3,
        "start_offset_minutes": 15,
        "duration_minutes": None,
        "error_message": "Captcha detectado. Requiere intervención manual.",
        "events": [
            (
                EventLog.EventType.STARTED,
                "Inicio de scraping judicial con perfil de navegador controlado.",
                {"channel": "dashboard"},
            ),
            (
                EventLog.EventType.CAPTCHA_DETECTED,
                "Captcha detectado durante la consulta.",
                {"captcha_provider": "demo"},
            ),
            (
                EventLog.EventType.BLOCKED,
                "Job bloqueado y derivado a revisión operativa.",
                {"manual_review_required": True},
            ),
        ],
    },
    {
        "slug": "experian-running",
        "source_name": "Experian Mock",
        "job_type": AutomationJob.JobType.VALIDATE,
        "status": AutomationJob.Status.RUNNING,
        "priority": AutomationJob.Priority.NORMAL,
        "attempts": 1,
        "max_attempts": 3,
        "start_offset_minutes": 5,
        "duration_minutes": None,
        "error_message": "",
        "events": [
            (
                EventLog.EventType.STARTED,
                "Validación en curso para respuesta de proveedor externo.",
                {"channel": "dashboard"},
            ),
        ],
    },
]


class Command(BaseCommand):
    help = (
        "Genera fuentes, jobs y eventos demo para el módulo de automatizaciones, "
        "respetando el aislamiento por organización."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--organization-slug",
            help="Limita la generación a una organización específica por slug.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        """Sincroniza fuentes y jobs demo por organización activa."""
        organization_slug = options.get("organization_slug")
        organizations = self._get_organizations(organization_slug=organization_slug)

        total_sources = 0
        total_jobs = 0
        total_events = 0

        for organization in organizations:
            sources_by_name = self._sync_data_sources(organization=organization)
            source_count, job_count, event_count = self._sync_jobs_for_organization(
                organization=organization,
                sources_by_name=sources_by_name,
            )
            total_sources += source_count
            total_jobs += job_count
            total_events += event_count

        self.stdout.write(
            self.style.SUCCESS(
                "Datos demo de automatizaciones generados correctamente."
            )
        )
        self.stdout.write(f"Organizaciones procesadas: {organizations.count()}")
        self.stdout.write(f"Fuentes activas sincronizadas: {total_sources}")
        self.stdout.write(f"Jobs sincronizados: {total_jobs}")
        self.stdout.write(f"Eventos sincronizados: {total_events}")

    def _get_organizations(self, organization_slug=None):
        """Obtiene organizaciones activas, opcionalmente filtradas por slug."""
        organizations = Organization.objects.filter(is_active=True).order_by("name")
        if organization_slug:
            organizations = organizations.filter(slug=organization_slug)
            if not organizations.exists():
                raise CommandError(
                    f"No existe una organización activa con slug '{organization_slug}'."
                )

        if not organizations.exists():
            raise CommandError(
                "No hay organizaciones activas. Ejecuta primero 'seed_demo_organizations'."
            )

        return organizations

    def _sync_data_sources(self, organization):
        """Crea o actualiza las fuentes demo asociadas a una organización."""
        sources_by_name = {}

        for source_data in DATA_SOURCES:
            data_source, _ = DataSource.objects.update_or_create(
                organization=organization,
                name=source_data["name"],
                defaults={
                    "source_type": source_data["source_type"],
                    "requires_login": source_data["requires_login"],
                    "uses_cookies": source_data["uses_cookies"],
                    "supports_cache": source_data["supports_cache"],
                    "block_risk_level": source_data["block_risk_level"],
                    "is_active": True,
                },
            )
            sources_by_name[data_source.name] = data_source

        return sources_by_name

    def _sync_jobs_for_organization(self, organization, sources_by_name):
        """Crea o actualiza los jobs demo visibles para una organización."""
        total_sources = len(sources_by_name)
        total_jobs = 0
        total_events = 0
        triggered_by = self._get_trigger_user_for_organization(
            organization=organization
        )
        now = timezone.now()

        for index, blueprint in enumerate(JOB_BLUEPRINTS, start=1):
            data_source = sources_by_name[blueprint["source_name"]]
            started_at = now - timedelta(minutes=blueprint["start_offset_minutes"])
            finished_at = None

            if blueprint["duration_minutes"] is not None:
                finished_at = started_at + timedelta(
                    minutes=blueprint["duration_minutes"]
                )

            job, _ = AutomationJob.objects.update_or_create(
                organization=organization,
                data_source=data_source,
                job_type=blueprint["job_type"],
                status=blueprint["status"],
                attempts=blueprint["attempts"],
                defaults={
                    "priority": blueprint["priority"],
                    "max_attempts": blueprint["max_attempts"],
                    "started_at": started_at,
                    "finished_at": finished_at,
                    "error_message": blueprint["error_message"],
                    "triggered_by": triggered_by,
                },
            )
            if job.created_at != started_at:
                AutomationJob.objects.filter(pk=job.pk).update(created_at=started_at)
                job.created_at = started_at

            event_count = self._sync_events_for_job(
                organization=organization,
                job=job,
                blueprint=blueprint,
                base_timestamp=started_at,
                sequence=index,
            )
            total_jobs += 1
            total_events += event_count

        return total_sources, total_jobs, total_events

    def _sync_events_for_job(
        self,
        organization,
        job,
        blueprint,
        base_timestamp,
        sequence,
    ):
        """Reemplaza los eventos de un job usando el blueprint demo definido."""
        EventLog.objects.filter(job=job).delete()

        events_created = 0
        for offset, (event_type, message, metadata_json) in enumerate(
            blueprint["events"], start=1
        ):
            event = EventLog.objects.create(
                organization=organization,
                job=job,
                event_type=event_type,
                message=message,
                metadata_json=metadata_json,
            )
            created_at = base_timestamp + timedelta(minutes=offset + sequence)
            EventLog.objects.filter(pk=event.pk).update(created_at=created_at)
            events_created += 1

        return events_created

    def _get_trigger_user_for_organization(self, organization):
        """Resuelve el usuario operativo por defecto para jobs demo del tenant."""
        return get_default_active_user_for_organization(organization)

"""Comando para enviar jobs del módulo a la cola Celery."""

from django.core.management.base import BaseCommand

from src.apps.automations.models import AutomationJob
from src.apps.automations.services import get_queueable_jobs
from src.apps.automations.tasks import enqueue_automation_jobs


class Command(BaseCommand):
    help = (
        "Encola jobs de automatización con estado pendiente o retry para ser "
        "procesados por workers Celery."
    )

    def add_arguments(self, parser):
        """Define filtros opcionales para limitar qué jobs se encolan."""
        parser.add_argument(
            "--job-id",
            type=int,
            help="Encola un job puntual por su identificador.",
        )
        parser.add_argument(
            "--organization-slug",
            help="Limita la cola a jobs de una organización específica.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            help="Limita la cantidad total de jobs enviados a la cola.",
        )

    def handle(self, *args, **options):
        """Resuelve el queryset elegible y envía cada job al broker Redis."""
        queryset = self._get_queryset(options=options)
        queued_jobs = enqueue_automation_jobs(queryset)

        self.stdout.write(self.style.SUCCESS("Jobs enviados a la cola correctamente."))
        self.stdout.write(f"Jobs encolados: {queued_jobs}")

    def _get_queryset(self, options):
        """Construye el queryset de jobs elegibles según los filtros recibidos."""
        queryset = get_queueable_jobs(AutomationJob.objects.with_related())

        job_id = options.get("job_id")
        organization_slug = options.get("organization_slug")
        limit = options.get("limit")

        if job_id:
            queryset = queryset.filter(pk=job_id)

        if organization_slug:
            queryset = queryset.filter(organization__slug=organization_slug)

        queryset = queryset.order_by("priority", "created_at")

        if limit:
            queryset = queryset[:limit]

        return queryset

"""Servicios internos del módulo de automatizaciones."""

from django.db import transaction
from django.utils import timezone

from src.apps.automations.models import AutomationJob, DataSource, EventLog


def get_job_for_execution(job_id):
    """Obtiene un job con sus relaciones necesarias para procesarlo en background."""
    return AutomationJob.objects.with_related().get(pk=job_id)


def get_queueable_jobs(queryset):
    """Filtra jobs que pueden ser enviados a la cola en el estado actual."""
    return queryset.filter(
        status__in=[
            AutomationJob.Status.PENDING,
            AutomationJob.Status.RETRY,
        ]
    )


def get_active_data_sources_for_organization(organization):
    """Obtiene las fuentes activas disponibles para una organización."""
    return DataSource.objects.with_related().active().filter(organization=organization)


def create_job_event(job, event_type, message, metadata_json=None):
    """Registra un evento operativo asociado a un job de automatización."""
    return EventLog.objects.create(
        organization=job.organization,
        job=job,
        event_type=event_type,
        message=message,
        metadata_json=metadata_json or {},
    )


def mark_job_as_running(job):
    """Marca un job como en ejecución y registra el inicio del procesamiento."""
    job.status = AutomationJob.Status.RUNNING
    if job.started_at is None:
        job.started_at = timezone.now()
    job.error_message = ""
    job.save(update_fields=["status", "started_at", "error_message", "updated_at"])
    create_job_event(
        job=job,
        event_type=EventLog.EventType.STARTED,
        message="Job enviado a worker para su ejecución.",
        metadata_json={"job_type": job.job_type},
    )


def mark_job_as_done(job, message, metadata_json=None):
    """Cierra un job como completado y registra su finalización exitosa."""
    job.status = AutomationJob.Status.DONE
    job.finished_at = timezone.now()
    job.error_message = ""
    job.save(update_fields=["status", "finished_at", "error_message", "updated_at"])
    create_job_event(
        job=job,
        event_type=EventLog.EventType.SUCCESS,
        message=message,
        metadata_json=metadata_json,
    )


def mark_job_as_retry(job, message, metadata_json=None):
    """Marca un job para reintento y deja evidencia del backoff aplicado."""
    job.status = AutomationJob.Status.RETRY
    job.finished_at = None
    job.error_message = message
    job.save(update_fields=["status", "finished_at", "error_message", "updated_at"])
    create_job_event(
        job=job,
        event_type=EventLog.EventType.RETRY_SCHEDULED,
        message=message,
        metadata_json=metadata_json,
    )


def mark_job_as_blocked(job, message, metadata_json=None):
    """Marca un job como bloqueado cuando requiere intervención manual."""
    job.status = AutomationJob.Status.BLOCKED
    job.finished_at = timezone.now()
    job.error_message = message
    job.save(update_fields=["status", "finished_at", "error_message", "updated_at"])
    create_job_event(
        job=job,
        event_type=EventLog.EventType.BLOCKED,
        message=message,
        metadata_json=metadata_json,
    )


def mark_job_as_failed(job, message, metadata_json=None):
    """Marca un job como fallido cuando ya no corresponde seguir reintentando."""
    job.status = AutomationJob.Status.FAILED
    job.finished_at = timezone.now()
    job.error_message = message
    job.save(update_fields=["status", "finished_at", "error_message", "updated_at"])
    create_job_event(
        job=job,
        event_type=EventLog.EventType.ERROR,
        message=message,
        metadata_json=metadata_json,
    )


@transaction.atomic
def create_jobs_for_company(company, triggered_by):
    """Crea jobs pendientes multi-fuente para una empresa del tenant activo."""
    data_sources = get_active_data_sources_for_organization(company.organization)
    created_jobs = []

    for data_source in data_sources:
        job = AutomationJob.objects.create(
            organization=company.organization,
            company=company,
            data_source=data_source,
            job_type=AutomationJob.JobType.SCRAPE,
            status=AutomationJob.Status.PENDING,
            priority=AutomationJob.Priority.NORMAL,
            triggered_by=triggered_by,
        )
        create_job_event(
            job=job,
            event_type=EventLog.EventType.INFO,
            message="Job creado desde la interfaz para consulta multi-fuente.",
            metadata_json={"company_id": company.id},
        )
        created_jobs.append(job)

    return created_jobs


@transaction.atomic
def execute_automation_job(job_id):
    """Ejecuta un job en background con reglas operativas demo del módulo."""
    job = get_job_for_execution(job_id)
    previous_attempts = job.attempts
    job.attempts = previous_attempts + 1
    job.save(update_fields=["attempts", "updated_at"])

    mark_job_as_running(job)

    if job.data_source.requires_login:
        create_job_event(
            job=job,
            event_type=EventLog.EventType.LOGIN,
            message="Autenticación operativa completada para la fuente.",
            metadata_json={"uses_cookies": job.data_source.uses_cookies},
        )

    if (
        job.data_source.block_risk_level == job.data_source.BlockRiskLevel.HIGH
        and job.job_type == AutomationJob.JobType.SCRAPE
    ):
        create_job_event(
            job=job,
            event_type=EventLog.EventType.CAPTCHA_DETECTED,
            message="Captcha detectado durante la ejecución del worker.",
            metadata_json={"source": job.data_source.name},
        )
        mark_job_as_blocked(
            job=job,
            message="Job bloqueado por captcha o verificación manual requerida.",
            metadata_json={"attempts": job.attempts},
        )
        return job

    if previous_attempts + 1 < job.max_attempts and job.job_type in {
        AutomationJob.JobType.VALIDATE,
        AutomationJob.JobType.SCRAPE,
    }:
        mark_job_as_retry(
            job=job,
            message="Worker solicita reintento controlado con backoff exponencial.",
            metadata_json={"next_attempt": job.attempts + 1},
        )
        return job

    if job.data_source.supports_cache and job.job_type == AutomationJob.JobType.EXTRACT:
        create_job_event(
            job=job,
            event_type=EventLog.EventType.CACHE_HIT,
            message="Worker reutilizó una respuesta reciente desde caché operativa.",
            metadata_json={"ttl_seconds": 300},
        )

    if job.max_attempts and job.attempts > job.max_attempts:
        mark_job_as_failed(
            job=job,
            message="El job excedió el máximo de intentos permitido.",
            metadata_json={"attempts": job.attempts},
        )
        return job

    mark_job_as_done(
        job=job,
        message="Procesamiento completado por worker Celery.",
        metadata_json={"duration_seconds": job.duration_seconds},
    )
    return job

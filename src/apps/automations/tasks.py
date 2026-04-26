"""Tareas asíncronas del módulo de automatizaciones."""

from celery import shared_task

from src.apps.automations.services import execute_automation_job


@shared_task(name="automations.execute_automation_job")
def execute_automation_job_task(job_id):
    """Despacha la ejecución de un job de automatización a un worker Celery."""
    execute_automation_job(job_id)


def enqueue_automation_job(job):
    """Envía un job individual a Celery para su procesamiento en background."""
    execute_automation_job_task.delay(job.id)


def enqueue_automation_jobs(jobs_queryset):
    """Encola múltiples jobs y retorna la cantidad total enviada al broker."""
    queued_jobs = 0

    for job in jobs_queryset:
        enqueue_automation_job(job)
        queued_jobs += 1

    return queued_jobs

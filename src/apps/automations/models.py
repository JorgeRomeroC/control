from django.conf import settings
from django.db import models
from django.utils import timezone


class DataSourceQuerySet(models.QuerySet):
    def active(self):
        """Retorna solo fuentes habilitadas para operación."""
        return self.filter(is_active=True)

    def with_related(self):
        """Incluye la organización para evitar consultas extra."""
        return self.select_related("organization")


class AutomationJobQuerySet(models.QuerySet):
    def with_related(self):
        """Incluye relaciones clave para dashboard, workers y admin."""
        return self.select_related(
            "organization",
            "company",
            "data_source",
            "triggered_by",
        )

    def pending(self):
        """Filtra jobs pendientes de ejecución."""
        return self.filter(status=AutomationJob.Status.PENDING)

    def running(self):
        """Filtra jobs en ejecución."""
        return self.filter(status=AutomationJob.Status.RUNNING)

    def retrying(self):
        """Filtra jobs marcados para reintento."""
        return self.filter(status=AutomationJob.Status.RETRY)

    def blocked(self):
        """Filtra jobs detenidos por bloqueo o revisión manual."""
        return self.filter(status=AutomationJob.Status.BLOCKED)

    def done(self):
        """Filtra jobs completados exitosamente."""
        return self.filter(status=AutomationJob.Status.DONE)


class EventLogQuerySet(models.QuerySet):
    def with_related(self):
        """Incluye job, empresa y fuente para trazabilidad sin N+1."""
        return self.select_related(
            "organization",
            "job",
            "job__company",
            "job__data_source",
        )


class DataSource(models.Model):
    class SourceType(models.TextChoices):
        TAX = "tax", "Tributaria"
        JUDICIAL = "judicial", "Judicial"
        CREDIT = "credit", "Riesgo comercial"
        MOCK = "mock", "Mock"
        OTHER = "other", "Otra"

    class BlockRiskLevel(models.TextChoices):
        LOW = "low", "Bajo"
        MEDIUM = "medium", "Medio"
        HIGH = "high", "Alto"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="data_sources",
        verbose_name="organización",
    )
    name = models.CharField(max_length=120, verbose_name="nombre")
    source_type = models.CharField(
        max_length=20,
        choices=SourceType.choices,
        default=SourceType.MOCK,
        verbose_name="tipo de fuente",
    )
    requires_login = models.BooleanField(default=False, verbose_name="requiere login")
    uses_cookies = models.BooleanField(default=False, verbose_name="usa cookies")
    supports_cache = models.BooleanField(default=True, verbose_name="permite caché")
    block_risk_level = models.CharField(
        max_length=10,
        choices=BlockRiskLevel.choices,
        default=BlockRiskLevel.MEDIUM,
        verbose_name="riesgo de bloqueo",
    )
    is_active = models.BooleanField(default=True, verbose_name="activa")
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="fecha de creación"
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="fecha de actualización"
    )

    objects = DataSourceQuerySet.as_manager()

    class Meta:
        ordering = ["organization__name", "name"]
        verbose_name = "fuente de datos"
        verbose_name_plural = "fuentes de datos"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"],
                name="unique_data_source_name_per_organization",
            )
        ]

    def __str__(self):
        """Retorna una etiqueta legible para la fuente y su tenant."""
        return f"{self.name} ({self.organization})"


class AutomationJob(models.Model):
    class JobType(models.TextChoices):
        LOGIN = "login", "Login"
        SCRAPE = "scrape", "Scrape"
        VALIDATE = "validate", "Validación"
        EXTRACT = "extract", "Extracción"
        SYNC = "sync", "Sincronización"

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        RUNNING = "running", "En ejecución"
        RETRY = "retry", "Reintento"
        FAILED = "failed", "Fallido"
        DONE = "done", "Completado"
        BLOCKED = "blocked", "Bloqueado"

    class Priority(models.IntegerChoices):
        LOW = 10, "Baja"
        NORMAL = 20, "Normal"
        HIGH = 30, "Alta"
        URGENT = 40, "Urgente"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="automation_jobs",
        verbose_name="organización",
    )
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="automation_jobs",
        verbose_name="empresa",
    )
    data_source = models.ForeignKey(
        DataSource,
        on_delete=models.PROTECT,
        related_name="jobs",
        verbose_name="fuente de datos",
    )
    job_type = models.CharField(
        max_length=20,
        choices=JobType.choices,
        default=JobType.SCRAPE,
        verbose_name="tipo de job",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="estado",
    )
    priority = models.IntegerField(
        choices=Priority.choices,
        default=Priority.NORMAL,
        verbose_name="prioridad",
    )
    attempts = models.PositiveSmallIntegerField(default=0, verbose_name="intentos")
    max_attempts = models.PositiveSmallIntegerField(
        default=3, verbose_name="máximo de intentos"
    )
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="inicio",
    )
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="término",
    )
    error_message = models.TextField(
        blank=True,
        verbose_name="mensaje de error",
    )
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="triggered_automation_jobs",
        verbose_name="disparado por",
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="fecha de creación"
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="fecha de actualización"
    )

    objects = AutomationJobQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "job de automatización"
        verbose_name_plural = "jobs de automatización"

    def __str__(self):
        """Retorna una etiqueta operativa compacta del job."""
        return f"{self.get_job_type_display()} - {self.data_source.name}"

    @property
    def duration_seconds(self):
        """Calcula la duración usando el tiempo actual si el job sigue abierto."""
        if self.started_at is None:
            return None
        finished_at = self.finished_at or timezone.now()
        return max((finished_at - self.started_at).total_seconds(), 0)


class EventLog(models.Model):
    class EventType(models.TextChoices):
        STARTED = "started", "Inicio"
        LOGIN = "login", "Login"
        CACHE_HIT = "cache_hit", "Cache hit"
        RETRY_SCHEDULED = "retry_scheduled", "Reintento programado"
        CAPTCHA_DETECTED = "captcha_detected", "Captcha detectado"
        SESSION_EXPIRED = "session_expired", "Sesión expirada"
        BLOCKED = "blocked", "Bloqueo"
        SUCCESS = "success", "Finalización exitosa"
        ERROR = "error", "Error"
        INFO = "info", "Información"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="event_logs",
        verbose_name="organización",
    )
    job = models.ForeignKey(
        AutomationJob,
        on_delete=models.CASCADE,
        related_name="event_logs",
        verbose_name="job",
    )
    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
        default=EventType.INFO,
        verbose_name="tipo de evento",
    )
    message = models.CharField(max_length=255, verbose_name="mensaje")
    metadata_json = models.JSONField(default=dict, blank=True, verbose_name="metadata")
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="fecha de creación"
    )

    objects = EventLogQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "log de evento"
        verbose_name_plural = "logs de eventos"

    def __str__(self):
        """Retorna una representación compacta del evento operativo."""
        return f"{self.get_event_type_display()} - {self.message}"

from django.db import models


class CompanyQuerySet(models.QuerySet):
    """Helpers de consulta para el dominio de empresas del tenant."""

    def with_related(self):
        """Incluye la organización para evitar consultas extra en listados."""
        return self.select_related("organization")


class Company(models.Model):
    """Representa una empresa consultable dentro de una organización cliente."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="companies",
        verbose_name="organización",
    )
    rut = models.CharField(max_length=20, verbose_name="RUT")
    razon_social = models.CharField(max_length=255, verbose_name="razón social")
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="fecha de creación",
    )

    objects = CompanyQuerySet.as_manager()

    class Meta:
        ordering = ["razon_social", "rut"]
        verbose_name = "empresa"
        verbose_name_plural = "empresas"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "rut"],
                name="unique_company_rut_per_organization",
            )
        ]

    def __str__(self):
        """Retorna una representación legible para admin y templates."""
        return f"{self.razon_social} ({self.rut})"

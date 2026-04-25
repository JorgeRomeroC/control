from django.conf import settings
from django.db import models


class Organization(models.Model):
    name = models.CharField(max_length=150, verbose_name="nombre")
    slug = models.SlugField(max_length=160, unique=True, verbose_name="slug")
    is_active = models.BooleanField(default=True, verbose_name="activa")
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="fecha de creación"
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="fecha de actualización"
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "organización"
        verbose_name_plural = "organizaciones"

    def __str__(self):
        return self.name


class OrganizationMembershipQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True, organization__is_active=True)

    def with_related(self):
        return self.select_related("user", "organization")


class OrganizationMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Propietario"
        ADMIN = "admin", "Administrador"
        ANALYST = "analyst", "Analista"
        OPERATOR = "operator", "Operador"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organization_memberships",
        verbose_name="usuario",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="organización",
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.OPERATOR,
        verbose_name="rol",
    )
    is_active = models.BooleanField(default=True, verbose_name="activa")
    is_default = models.BooleanField(
        default=False, verbose_name="organización por defecto"
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="fecha de creación"
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="fecha de actualización"
    )

    objects = OrganizationMembershipQuerySet.as_manager()

    class Meta:
        ordering = ["organization__name", "user__username"]
        verbose_name = "membresía de organización"
        verbose_name_plural = "membresías de organización"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "organization"],
                name="unique_user_organization_membership",
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_default=True),
                name="unique_default_organization_per_user",
            ),
        ]

    def __str__(self):
        return f"{self.user} -> {self.organization}"

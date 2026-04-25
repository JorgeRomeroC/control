from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(unique=True, verbose_name="correo electrónico")
    full_name = models.CharField(
        max_length=255, blank=True, verbose_name="nombre completo"
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="fecha de creación"
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="fecha de actualización"
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        ordering = ["username"]
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    @property
    def active_organization_membership(self):
        prefetched_memberships = getattr(self, "_prefetched_objects_cache", {}).get(
            "organization_memberships"
        )
        if prefetched_memberships is not None:
            active_memberships = [
                membership
                for membership in prefetched_memberships
                if membership.is_active and membership.organization.is_active
            ]
            if not active_memberships:
                return None

            active_memberships.sort(
                key=lambda membership: (
                    not membership.is_default,
                    membership.organization.name.lower(),
                )
            )
            return active_memberships[0]

        return (
            self.organization_memberships.select_related("organization")
            .filter(is_active=True, organization__is_active=True)
            .order_by("-is_default", "organization__name")
            .first()
        )

    @property
    def active_organization(self):
        membership = self.active_organization_membership
        if membership is None:
            return None
        return membership.organization

    def __str__(self):
        return self.full_name or self.username

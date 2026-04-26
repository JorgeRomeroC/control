from django.core.exceptions import ImproperlyConfigured

from src.apps.organizations.services import get_active_organization_for_user


def filter_queryset_by_active_organization(
    queryset, user, organization_field="organization"
):
    """Filtra un queryset usando la organización activa resuelta para el usuario."""
    organization = get_active_organization_for_user(user)
    if organization is None:
        return queryset.none()

    return queryset.filter(**{organization_field: organization})


class ActiveOrganizationQuerySetMixin:
    organization_field = "organization"

    def get_base_queryset(self):
        """Retorna el queryset base ya restringido al tenant activo del request."""
        if not hasattr(self, "request"):
            raise ImproperlyConfigured(
                "ActiveOrganizationQuerysetMixin requiere self.request para filtrar por organización."
            )

        base_queryset = super().get_queryset()
        return filter_queryset_by_active_organization(
            queryset=base_queryset,
            user=self.request.user,
            organization_field=self.organization_field,
        )

    def get_queryset(self):
        """Expone el queryset final tenant-aware para vistas basadas en clases."""
        return self.get_base_queryset()

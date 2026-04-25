from django.core.exceptions import ImproperlyConfigured


def filter_queryset_by_active_organization(
    queryset, user, organization_field="organization"
):
    organization = getattr(user, "active_organization", None)
    if organization is None:
        return queryset.none()

    return queryset.filter(**{organization_field: organization})


class ActiveOrganizationQuerySetMixin:
    organization_field = "organization"

    def get_base_queryset(self):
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
        return self.get_base_queryset()

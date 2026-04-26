from src.apps.organizations.models import OrganizationMembership


def get_active_organization_membership_for_user(user):
    """Resuelve la membresía activa priorizando la organización por defecto."""
    prefetched_memberships = getattr(user, "_prefetched_objects_cache", {}).get(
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
        OrganizationMembership.objects.with_related()
        .active()
        .filter(user=user)
        .order_by("-is_default", "organization__name")
        .first()
    )


def get_active_organization_for_user(user):
    """Obtiene la organización activa del usuario a partir de su membresía vigente."""
    membership = get_active_organization_membership_for_user(user)
    if membership is None:
        return None
    return membership.organization


def get_default_active_user_for_organization(organization):
    """Devuelve el usuario preferente de una organización activa para tareas demo."""
    membership = (
        OrganizationMembership.objects.with_related()
        .active()
        .filter(organization=organization)
        .order_by("-is_default", "user__username")
        .first()
    )
    if membership is None:
        return None
    return membership.user

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.views.generic import TemplateView

from src.apps.organizations.models import OrganizationMembership
from src.core.tenancy import filter_queryset_by_active_organization


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        active_membership = self.request.user.active_organization_membership
        active_organization = self.request.user.active_organization

        if active_organization is None or active_membership is None:
            context.update(
                {
                    "active_organization": None,
                    "active_membership": None,
                    "memberships": OrganizationMembership.objects.none(),
                    "user_memberships": OrganizationMembership.objects.none(),
                    "stats": {
                        "active_members_count": 0,
                        "admin_members_count": 0,
                        "analyst_members_count": 0,
                        "multi_organization_members_count": 0,
                    },
                }
            )
            return context

        organization_memberships = filter_queryset_by_active_organization(
            queryset=OrganizationMembership.objects.with_related().active(),
            user=self.request.user,
        )
        organization_memberships = organization_memberships.order_by(
            "-is_default",
            "user__full_name",
            "user__username",
        )
        user_memberships = (
            OrganizationMembership.objects.with_related()
            .active()
            .filter(user=self.request.user)
            .order_by("-is_default", "organization__name")
        )
        stats = organization_memberships.aggregate(
            active_members_count=Count("id"),
            admin_members_count=Count(
                "id", filter=Q(role=OrganizationMembership.Role.ADMIN)
            ),
            analyst_members_count=Count(
                "id", filter=Q(role=OrganizationMembership.Role.ANALYST)
            ),
        )
        stats["multi_organization_members_count"] = (
            organization_memberships.values("user_id")
            .annotate(
                active_organizations_count=Count(
                    "user__organization_memberships__organization_id",
                    filter=Q(user__organization_memberships__is_active=True),
                    distinct=True,
                )
            )
            .filter(active_organizations_count__gt=1)
            .count()
        )

        context.update(
            {
                "active_organization": active_organization,
                "active_membership": active_membership,
                "memberships": organization_memberships,
                "user_memberships": user_memberships,
                "stats": stats,
            }
        )
        return context

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.utils import timezone
from django.views.generic import TemplateView

from src.apps.automations.models import AutomationJob, DataSource, EventLog
from src.apps.organizations.models import OrganizationMembership
from src.apps.organizations.services import get_active_organization_membership_for_user
from src.core.tenancy import filter_queryset_by_active_organization


class DashboardLayoutMixin(LoginRequiredMixin):
    page_title = "Dashboard"
    active_nav = "dashboard"

    def get_layout_context(self):
        """Arma el contexto común del dashboard respetando el tenant activo."""
        active_membership = get_active_organization_membership_for_user(
            self.request.user
        )
        active_organization = None
        if active_membership is not None:
            active_organization = active_membership.organization
        self.active_membership = active_membership
        self.active_organization = active_organization
        if active_organization is None or active_membership is None:
            return {
                "active_organization": None,
                "active_membership": None,
                "memberships": OrganizationMembership.objects.none(),
                "user_memberships": OrganizationMembership.objects.none(),
                "stats": {
                    "active_members_count": 0,
                    "admin_members_count": 0,
                    "analyst_members_count": 0,
                    "multi_organization_members_count": 0,
                    "jobs_today_count": 0,
                    "jobs_success_count": 0,
                    "jobs_retry_count": 0,
                    "jobs_blocked_count": 0,
                    "active_sources_count": 0,
                    "login_sources_count": 0,
                    "cache_sources_count": 0,
                },
                "recent_jobs": AutomationJob.objects.none(),
                "recent_events": EventLog.objects.none(),
                "source_statuses": DataSource.objects.none(),
                "all_jobs": AutomationJob.objects.none(),
                "all_events": EventLog.objects.none(),
                "all_data_sources": DataSource.objects.none(),
            }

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
        jobs_queryset = filter_queryset_by_active_organization(
            queryset=AutomationJob.objects.with_related(),
            user=self.request.user,
        )
        source_statuses = filter_queryset_by_active_organization(
            queryset=DataSource.objects.with_related(),
            user=self.request.user,
        ).annotate(
            total_jobs=Count("jobs"),
            running_jobs=Count(
                "jobs",
                filter=Q(jobs__status=AutomationJob.Status.RUNNING),
            ),
            blocked_jobs=Count(
                "jobs",
                filter=Q(jobs__status=AutomationJob.Status.BLOCKED),
            ),
            done_jobs=Count(
                "jobs",
                filter=Q(jobs__status=AutomationJob.Status.DONE),
            ),
        )
        recent_events = filter_queryset_by_active_organization(
            queryset=EventLog.objects.with_related(),
            user=self.request.user,
        )
        today = timezone.localdate()
        stats.update(
            jobs_queryset.aggregate(
                jobs_today_count=Count("id", filter=Q(created_at__date=today)),
                jobs_success_count=Count(
                    "id", filter=Q(status=AutomationJob.Status.DONE)
                ),
                jobs_retry_count=Count(
                    "id", filter=Q(status=AutomationJob.Status.RETRY)
                ),
                jobs_blocked_count=Count(
                    "id", filter=Q(status=AutomationJob.Status.BLOCKED)
                ),
            )
        )
        stats.update(
            source_statuses.aggregate(
                active_sources_count=Count("id"),
                login_sources_count=Count("id", filter=Q(requires_login=True)),
                cache_sources_count=Count("id", filter=Q(supports_cache=True)),
            )
        )

        return {
            "active_organization": active_organization,
            "active_membership": active_membership,
            "memberships": organization_memberships,
            "user_memberships": user_memberships,
            "stats": stats,
            "recent_jobs": jobs_queryset[:8],
            "recent_events": recent_events[:8],
            "source_statuses": source_statuses.order_by("name"),
            "all_jobs": jobs_queryset,
            "all_events": recent_events,
            "all_data_sources": source_statuses.order_by("name"),
        }

    def get_context_data(self, **kwargs):
        """Extiende el contexto base con layout, navegación y datos del tenant."""
        context = super().get_context_data(**kwargs)
        context.update(self.get_layout_context())
        context.update(
            {
                "page_title": self.page_title,
                "active_nav": self.active_nav,
            }
        )
        return context


class DashboardView(DashboardLayoutMixin, TemplateView):
    template_name = "dashboard/index.html"
    page_title = "Dashboard"
    active_nav = "dashboard"


class MembersView(DashboardLayoutMixin, TemplateView):
    template_name = "dashboard/users.html"
    page_title = "Usuarios"
    active_nav = "users"


class DataSourcesView(DashboardLayoutMixin, TemplateView):
    template_name = "dashboard/data_sources.html"
    page_title = "Fuentes externas"
    active_nav = "data_sources"

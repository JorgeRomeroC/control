from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from src.apps.automations.models import AutomationJob, DataSource, EventLog
from src.apps.organizations.models import Organization, OrganizationMembership
from src.core.tenancy import filter_queryset_by_active_organization


class FilterQuerysetByActiveOrganizationTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="usuario_demo",
            email="demo@example.com",
            password="clave-segura-123",
        )
        self.organization_a = Organization.objects.create(
            name="Organización A",
            slug="organizacion-a",
        )
        self.organization_b = Organization.objects.create(
            name="Organización B",
            slug="organizacion-b",
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization_a,
            is_default=True,
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization_b,
        )

    def test_filter_queryset_by_active_organization_returns_only_active_organization_rows(
        self,
    ):
        queryset = OrganizationMembership.objects.with_related().order_by(
            "organization__name"
        )

        filtered_queryset = filter_queryset_by_active_organization(
            queryset=queryset,
            user=self.user,
        )

        self.assertQuerySetEqual(
            filtered_queryset,
            [self.organization_a],
            transform=lambda membership: membership.organization,
        )


class DashboardViewTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="usuario_dashboard",
            email="dashboard@example.com",
            password="ClaveSegura123!",
        )
        self.organization = Organization.objects.create(
            name="Organización Dashboard",
            slug="organizacion-dashboard",
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization,
            is_default=True,
            role=OrganizationMembership.Role.ADMIN,
        )

    def test_dashboard_requires_authentication(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_dashboard_renders_active_organization_for_authenticated_user(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Organización Dashboard")
        self.assertContains(response, "Resumen operativo")

    def test_dashboard_displays_only_automation_data_from_active_organization(self):
        other_organization = Organization.objects.create(
            name="Organización Externa",
            slug="organizacion-externa",
        )
        active_source = DataSource.objects.create(
            organization=self.organization,
            name="Equifax Mock",
            source_type=DataSource.SourceType.MOCK,
            block_risk_level=DataSource.BlockRiskLevel.LOW,
        )
        other_source = DataSource.objects.create(
            organization=other_organization,
            name="TGR",
            source_type=DataSource.SourceType.TAX,
            block_risk_level=DataSource.BlockRiskLevel.HIGH,
        )
        active_job = AutomationJob.objects.create(
            organization=self.organization,
            data_source=active_source,
            status=AutomationJob.Status.DONE,
            triggered_by=self.user,
        )
        AutomationJob.objects.create(
            organization=other_organization,
            data_source=other_source,
            status=AutomationJob.Status.BLOCKED,
        )
        EventLog.objects.create(
            organization=self.organization,
            job=active_job,
            event_type=EventLog.EventType.SUCCESS,
            message="Extracción completada para Equifax Mock.",
        )

        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Equifax Mock")
        self.assertContains(response, "Extracción completada para Equifax Mock.")
        self.assertNotContains(response, "TGR")

    def test_navigation_pages_render_for_authenticated_user(self):
        self.client.force_login(self.user)

        companies_response = self.client.get(reverse("dashboard_companies"))
        users_response = self.client.get(reverse("dashboard_users"))
        automations_response = self.client.get(reverse("dashboard_automations"))
        data_sources_response = self.client.get(reverse("dashboard_data_sources"))

        self.assertEqual(companies_response.status_code, 200)
        self.assertEqual(users_response.status_code, 200)
        self.assertEqual(automations_response.status_code, 200)
        self.assertEqual(data_sources_response.status_code, 200)
        self.assertContains(companies_response, "Registrar empresa")
        self.assertContains(users_response, "Usuarios del tenant")
        self.assertContains(automations_response, "Listado operativo de jobs")
        self.assertContains(data_sources_response, "Fuentes externas configuradas")

    def test_automations_page_filters_data_by_active_organization(self):
        other_organization = Organization.objects.create(
            name="Organización Externa 2",
            slug="organizacion-externa-2",
        )
        active_source = DataSource.objects.create(
            organization=self.organization,
            name="Experian Mock",
            source_type=DataSource.SourceType.MOCK,
        )
        other_source = DataSource.objects.create(
            organization=other_organization,
            name="Fuente Externa Ajena",
            source_type=DataSource.SourceType.OTHER,
        )
        active_job = AutomationJob.objects.create(
            organization=self.organization,
            data_source=active_source,
            status=AutomationJob.Status.RUNNING,
            triggered_by=self.user,
        )
        EventLog.objects.create(
            organization=self.organization,
            job=active_job,
            event_type=EventLog.EventType.STARTED,
            message="Job visible para la organización activa.",
        )
        AutomationJob.objects.create(
            organization=other_organization,
            data_source=other_source,
            status=AutomationJob.Status.FAILED,
        )

        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard_automations"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Experian Mock")
        self.assertContains(response, "Job visible para la organización activa.")
        self.assertNotContains(response, "Fuente Externa Ajena")

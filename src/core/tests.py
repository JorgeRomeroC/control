from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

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
        self.assertContains(response, "dashboard@example.com")

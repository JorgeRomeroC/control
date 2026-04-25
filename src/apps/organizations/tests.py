from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from src.apps.organizations.models import Organization, OrganizationMembership
from src.apps.organizations.services import (
    get_active_organization_for_user,
    get_active_organization_membership_for_user,
    get_default_active_user_for_organization,
)


class SeedDemoOrganizationsCommandTests(TestCase):
    def test_seed_demo_organizations_creates_base_data(self):
        output = StringIO()

        call_command("seed_demo_organizations", stdout=output)

        self.assertEqual(Organization.objects.count(), 3)
        self.assertEqual(get_user_model().objects.count(), 6)
        self.assertEqual(OrganizationMembership.objects.active().count(), 8)
        self.assertIn("Datos demo generados correctamente.", output.getvalue())


class OrganizationServicesTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.user = self.user_model.objects.create_user(
            username="usuario.organizacion",
            email="usuario.organizacion@example.com",
            password="ClaveSegura123!",
        )
        self.organization_a = Organization.objects.create(
            name="Organización A",
            slug="organizacion-a",
        )
        self.organization_b = Organization.objects.create(
            name="Organización B",
            slug="organizacion-b",
        )
        self.membership_default = OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization_a,
            role=OrganizationMembership.Role.ADMIN,
            is_default=True,
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization_b,
            role=OrganizationMembership.Role.ANALYST,
            is_default=False,
        )

    def test_get_active_organization_membership_for_user_returns_default_active_membership(
        self,
    ):
        membership = get_active_organization_membership_for_user(self.user)

        self.assertEqual(membership, self.membership_default)

    def test_get_active_organization_for_user_returns_membership_organization(self):
        organization = get_active_organization_for_user(self.user)

        self.assertEqual(organization, self.organization_a)

    def test_get_default_active_user_for_organization_returns_default_membership_user(
        self,
    ):
        user = get_default_active_user_for_organization(self.organization_a)

        self.assertEqual(user, self.user)

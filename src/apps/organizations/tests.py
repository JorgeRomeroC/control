from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from src.apps.organizations.models import Organization, OrganizationMembership


class SeedDemoOrganizationsCommandTests(TestCase):
    def test_seed_demo_organizations_creates_base_data(self):
        output = StringIO()

        call_command("seed_demo_organizations", stdout=output)

        self.assertEqual(Organization.objects.count(), 3)
        self.assertEqual(get_user_model().objects.count(), 6)
        self.assertEqual(OrganizationMembership.objects.active().count(), 8)
        self.assertIn("Datos demo generados correctamente.", output.getvalue())

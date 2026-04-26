from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from src.apps.automations.models import AutomationJob, DataSource, EventLog
from src.apps.automations.services import create_jobs_for_company
from src.apps.companies.models import Company
from src.apps.organizations.models import Organization, OrganizationMembership
from django.contrib.auth import get_user_model


class CompanyModelTests(TestCase):
    """Valida el comportamiento base del dominio de empresas."""

    def setUp(self):
        """Crea una organización base para asociar empresas del tenant."""
        self.organization = Organization.objects.create(
            name="Organización Companies",
            slug="organizacion-companies",
        )

    def test_company_string_representation_includes_razon_social_and_rut(self):
        """Retorna una etiqueta legible de la empresa para admin y listados."""
        company = Company.objects.create(
            organization=self.organization,
            rut="76.123.456-7",
            razon_social="Servicios Factoring Demo SpA",
        )

        self.assertEqual(
            str(company),
            "Servicios Factoring Demo SpA (76.123.456-7)",
        )

    def test_company_rut_is_unique_per_organization(self):
        """Restringe duplicados de RUT dentro del mismo tenant."""
        Company.objects.create(
            organization=self.organization,
            rut="76.123.456-7",
            razon_social="Servicios Factoring Demo SpA",
        )

        with self.assertRaises(IntegrityError):
            Company.objects.create(
                organization=self.organization,
                rut="76.123.456-7",
                razon_social="Otra razón social",
            )


class CompanyOperationsTests(TestCase):
    """Valida creación operativa de jobs y flujos básicos desde la interfaz."""

    def setUp(self):
        """Prepara organización, usuario y fuente para empresas del tenant."""
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="companies.demo",
            email="companies.demo@example.com",
            password="ClaveSegura123!",
        )
        self.organization = Organization.objects.create(
            name="Organización Operativa Companies",
            slug="organizacion-operativa-companies",
        )
        OrganizationMembership.objects.create(
            user=self.user,
            organization=self.organization,
            role=OrganizationMembership.Role.ADMIN,
            is_default=True,
        )
        self.company = Company.objects.create(
            organization=self.organization,
            rut="76.555.444-3",
            razon_social="Cliente Objetivo Demo SpA",
        )
        DataSource.objects.create(
            organization=self.organization,
            name="Equifax Mock",
            source_type=DataSource.SourceType.MOCK,
        )
        DataSource.objects.create(
            organization=self.organization,
            name="Poder Judicial Demo",
            source_type=DataSource.SourceType.JUDICIAL,
        )

    def test_create_jobs_for_company_creates_one_job_per_active_source(self):
        """Crea jobs pendientes por empresa usando las fuentes activas del tenant."""
        created_jobs = create_jobs_for_company(
            company=self.company,
            triggered_by=self.user,
        )

        self.assertEqual(len(created_jobs), 2)
        self.assertEqual(
            AutomationJob.objects.filter(company=self.company).count(),
            2,
        )
        self.assertEqual(
            EventLog.objects.filter(job__company=self.company).count(),
            2,
        )

    def test_companies_page_can_create_company_from_interface(self):
        """Permite registrar una empresa usando el formulario del dashboard."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("dashboard_companies"),
            {
                "action": "create_company",
                "rut": "76.999.888-7",
                "razon_social": "Nueva Empresa Demo Ltda",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Company.objects.filter(
                organization=self.organization,
                rut="76.999.888-7",
            ).exists()
        )
        self.assertContains(
            response,
            "Empresa",
        )
        self.assertContains(response, "Nueva Empresa Demo Ltda")

    def test_companies_page_can_create_jobs_for_selected_company(self):
        """Genera jobs multi-fuente desde la fila de una empresa visible en UI."""
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("dashboard_companies"),
            {
                "action": "launch_company_jobs",
                "company_id": self.company.id,
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            AutomationJob.objects.filter(company=self.company).count(),
            2,
        )
        self.assertContains(
            response,
            "Se generaron 2 job(s) para",
        )
        self.assertContains(response, "Cliente Objetivo Demo SpA")

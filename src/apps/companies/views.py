"""Vistas del módulo de empresas."""

from django.contrib import messages
from django.shortcuts import redirect
from django.views.generic import TemplateView

from src.apps.automations.services import create_jobs_for_company
from src.apps.companies.forms import CompanyForm
from src.apps.companies.models import Company
from src.core.tenancy import filter_queryset_by_active_organization
from src.core.views import DashboardLayoutMixin


class CompaniesDashboardView(DashboardLayoutMixin, TemplateView):
    """Expone el listado y alta de empresas del tenant activo."""

    template_name = "dashboard/companies.html"
    page_title = "Empresas"
    active_nav = "companies"

    def get_context_data(self, **kwargs):
        """Agrega empresas del tenant y formulario de creación al contexto."""
        context = super().get_context_data(**kwargs)
        context["companies"] = self._get_companies_queryset()
        context["company_form"] = self._build_company_form()
        return context

    def post(self, request, *args, **kwargs):
        """Procesa altas de empresas y creación de jobs desde la interfaz."""
        self.get_layout_context()
        action = request.POST.get("action")

        if action == "create_company":
            return self._handle_create_company()

        if action == "launch_company_jobs":
            return self._handle_launch_company_jobs()

        messages.error(request, "La acción solicitada no es válida.")
        return redirect("dashboard_companies")

    def _handle_create_company(self):
        """Crea una empresa en la organización activa usando el formulario del módulo."""
        form = self._build_company_form(data=self.request.POST)
        if not form.is_valid():
            for field_errors in form.errors.values():
                for error in field_errors:
                    messages.error(self.request, error)
            return redirect("dashboard_companies")

        company = form.save(commit=False)
        company.organization = self.active_organization
        company.save()
        messages.success(
            self.request,
            f"Empresa '{company.razon_social}' registrada correctamente.",
        )
        return redirect("dashboard_companies")

    def _handle_launch_company_jobs(self):
        """Crea jobs multi-fuente para la empresa seleccionada desde la UI."""
        company = (
            self._get_companies_queryset()
            .filter(pk=self.request.POST.get("company_id"))
            .first()
        )
        if company is None:
            messages.error(
                self.request,
                "La empresa seleccionada no pertenece a la organización activa.",
            )
            return redirect("dashboard_companies")

        created_jobs = create_jobs_for_company(
            company=company,
            triggered_by=self.request.user,
        )
        messages.success(
            self.request,
            f"Se generaron {len(created_jobs)} job(s) para '{company.razon_social}'.",
        )
        return redirect("dashboard_automations")

    def _build_company_form(self, data=None):
        """Construye el formulario de empresa limitado a la organización activa."""
        return CompanyForm(
            data=data,
            organization=self.active_organization,
        )

    def _get_companies_queryset(self):
        """Retorna empresas del tenant con relaciones necesarias para render."""
        return filter_queryset_by_active_organization(
            queryset=Company.objects.with_related(),
            user=self.request.user,
        )

"""Vistas del módulo de automatizaciones."""

from django.contrib import messages
from django.shortcuts import redirect
from django.views.generic import TemplateView

from src.apps.automations.forms import AutomationBulkActionForm
from src.apps.automations.models import AutomationJob
from src.apps.automations.services import get_queueable_jobs
from src.apps.automations.tasks import enqueue_automation_jobs
from src.core.tenancy import filter_queryset_by_active_organization
from src.core.views import DashboardLayoutMixin


class AutomationsDashboardView(DashboardLayoutMixin, TemplateView):
    """Expone la interfaz de automatizaciones y permite encolar jobs desde UI."""

    template_name = "dashboard/automations.html"
    page_title = "Automatizaciones"
    active_nav = "automations"

    def get_context_data(self, **kwargs):
        """Agrega al contexto el formulario masivo de acciones sobre jobs."""
        context = super().get_context_data(**kwargs)
        context["bulk_action_form"] = self._build_bulk_action_form()
        return context

    def post(self, request, *args, **kwargs):
        """Procesa acciones masivas enviadas desde la tabla de automatizaciones."""
        form = self._build_bulk_action_form(data=request.POST)
        if not form.is_valid():
            for error in form.non_field_errors():
                messages.error(request, error)
            return redirect("dashboard_automations")

        action = form.cleaned_data["action"]
        selected_jobs = form.cleaned_data["selected_jobs"]

        if action == AutomationBulkActionForm.ACTION_ENQUEUE_SELECTED:
            jobs_queryset = self._get_queueable_jobs_queryset().filter(
                pk__in=selected_jobs
            )
            queued_jobs = enqueue_automation_jobs(jobs_queryset)
            messages.success(
                request,
                f"{queued_jobs} job(s) seleccionados fueron enviados a la cola.",
            )
            return redirect("dashboard_automations")

        if action == AutomationBulkActionForm.ACTION_ENQUEUE_PENDING:
            queued_jobs = enqueue_automation_jobs(self._get_queueable_jobs_queryset())
            messages.success(
                request,
                f"{queued_jobs} job(s) pendientes o en retry fueron enviados a la cola.",
            )
            return redirect("dashboard_automations")

        messages.error(request, "La acción solicitada no es válida.")
        return redirect("dashboard_automations")

    def _build_bulk_action_form(self, data=None):
        """Construye el formulario usando solo jobs elegibles del tenant activo."""
        return AutomationBulkActionForm(
            data=data,
            eligible_jobs_queryset=self._get_queueable_jobs_queryset(),
        )

    def _get_jobs_queryset(self):
        """Retorna el queryset base de jobs visible para la organización activa."""
        return filter_queryset_by_active_organization(
            queryset=AutomationJob.objects.with_related(),
            user=self.request.user,
        )

    def _get_queueable_jobs_queryset(self):
        """Retorna solo jobs del tenant que pueden ser enviados a la cola."""
        return get_queueable_jobs(self._get_jobs_queryset())

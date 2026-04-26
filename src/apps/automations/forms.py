"""Formularios del módulo de automatizaciones."""

from django import forms


class AutomationBulkActionForm(forms.Form):
    """Valida acciones masivas sobre jobs visibles en la interfaz operativa."""

    ACTION_ENQUEUE_SELECTED = "enqueue_selected"
    ACTION_ENQUEUE_PENDING = "enqueue_pending"

    ACTION_CHOICES = (
        (ACTION_ENQUEUE_SELECTED, "Enviar seleccionados a cola"),
        (ACTION_ENQUEUE_PENDING, "Procesar pendientes"),
    )

    action = forms.ChoiceField(choices=ACTION_CHOICES)
    selected_jobs = forms.MultipleChoiceField(required=False)

    def __init__(self, *args, eligible_jobs_queryset, **kwargs):
        """Configura las opciones seleccionables usando jobs elegibles del tenant."""
        super().__init__(*args, **kwargs)
        self.eligible_jobs_queryset = eligible_jobs_queryset
        self.fields["selected_jobs"].choices = [
            (str(job.id), f"{job.id}:{job.data_source.name}")
            for job in eligible_jobs_queryset
        ]

    def clean_selected_jobs(self):
        """Normaliza los identificadores seleccionados a enteros."""
        selected_jobs = self.cleaned_data.get("selected_jobs", [])
        return [int(job_id) for job_id in selected_jobs]

    def clean(self):
        """Exige selección explícita cuando la acción es por checkbox."""
        cleaned_data = super().clean()
        action = cleaned_data.get("action")
        selected_jobs = cleaned_data.get("selected_jobs", [])

        if action == self.ACTION_ENQUEUE_SELECTED and not selected_jobs:
            raise forms.ValidationError(
                "Debes seleccionar al menos un job para enviarlo a cola."
            )

        return cleaned_data

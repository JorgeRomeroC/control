"""Formularios del módulo de empresas."""

from django import forms

from src.apps.companies.models import Company


class CompanyForm(forms.ModelForm):
    """Formulario para registrar empresas dentro del tenant activo."""

    class Meta:
        model = Company
        fields = ("rut", "razon_social")
        widgets = {
            "rut": forms.TextInput(
                attrs={
                    "class": "w-full rounded-xl border border-fire-border bg-white px-4 py-3 text-sm text-fire-dark placeholder:text-fire-muted focus:border-fire-primary focus:outline-none",
                    "placeholder": "76.123.456-7",
                }
            ),
            "razon_social": forms.TextInput(
                attrs={
                    "class": "w-full rounded-xl border border-fire-border bg-white px-4 py-3 text-sm text-fire-dark placeholder:text-fire-muted focus:border-fire-primary focus:outline-none",
                    "placeholder": "Nombre legal de la empresa",
                }
            ),
        }

    def __init__(self, *args, organization=None, **kwargs):
        """Recibe la organización activa para validar unicidad por tenant."""
        super().__init__(*args, **kwargs)
        self.organization = organization

    def clean_rut(self):
        """Valida que el RUT no exista repetido dentro de la organización activa."""
        rut = self.cleaned_data["rut"].strip()
        if self.organization is None:
            return rut

        if Company.objects.filter(organization=self.organization, rut=rut).exists():
            raise forms.ValidationError(
                "Ya existe una empresa con este RUT dentro de la organización activa."
            )
        return rut

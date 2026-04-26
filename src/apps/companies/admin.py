from django.contrib import admin

from src.apps.companies.models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    """Configuración de administración para empresas por organización."""

    list_display = ("razon_social", "rut", "organization", "created_at")
    list_filter = ("organization",)
    search_fields = ("razon_social", "rut", "organization__name")
    list_select_related = ("organization",)

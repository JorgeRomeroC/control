from django.contrib import admin

from src.apps.automations.models import AutomationJob, DataSource, EventLog


@admin.register(DataSource)
class DataSourceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "organization",
        "source_type",
        "requires_login",
        "supports_cache",
        "block_risk_level",
        "is_active",
    )
    list_filter = (
        "source_type",
        "requires_login",
        "supports_cache",
        "block_risk_level",
        "is_active",
        "organization",
    )
    search_fields = ("name", "organization__name", "organization__slug")
    list_select_related = ("organization",)


@admin.register(AutomationJob)
class AutomationJobAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "organization",
        "data_source",
        "job_type",
        "status",
        "priority",
        "attempts",
        "max_attempts",
        "triggered_by",
        "created_at",
    )
    list_filter = ("status", "job_type", "priority", "organization", "data_source")
    search_fields = (
        "data_source__name",
        "organization__name",
        "triggered_by__email",
        "error_message",
    )
    list_select_related = ("organization", "data_source", "triggered_by")
    readonly_fields = ("created_at", "updated_at")


@admin.register(EventLog)
class EventLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "organization", "job", "event_type", "message")
    list_filter = ("event_type", "organization", "job__data_source")
    search_fields = (
        "message",
        "job__data_source__name",
        "organization__name",
        "job__id",
    )
    list_select_related = ("organization", "job", "job__data_source")
    readonly_fields = ("created_at",)

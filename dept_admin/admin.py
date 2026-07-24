from django.contrib import admin
from .models import DepartmentSettings


@admin.register(DepartmentSettings)
class DepartmentSettingsAdmin(admin.ModelAdmin):
    list_display = [
        "department", "bsc_advisor_weight", "bsc_examiner_weight",
        "msc_internal_weight", "msc_external_weight",
        "bsc_external_required", "updated_at",
    ]
    list_filter  = ["department"]
    readonly_fields = ["updated_at", "updated_by"]

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
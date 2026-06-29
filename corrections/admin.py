from django.contrib import admin
from .models import CorrectionItem, CorrectionHistoryLog


class CorrectionHistoryInline(admin.TabularInline):
    model = CorrectionHistoryLog
    extra = 0
    readonly_fields = ["previous_status", "new_status", "changed_by", "notes", "changed_at"]


@admin.register(CorrectionItem)
class CorrectionItemAdmin(admin.ModelAdmin):
    list_display  = ["proposal", "order", "status", "raised_by", "addressed_at", "verified_at"]
    list_filter   = ["status", "raised_by_role"]
    search_fields = ["proposal__title", "description"]
    inlines       = [CorrectionHistoryInline]


@admin.register(CorrectionHistoryLog)
class CorrectionHistoryLogAdmin(admin.ModelAdmin):
    list_display = ["correction_item", "previous_status", "new_status", "changed_by", "changed_at"]
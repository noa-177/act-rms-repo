from django.contrib import admin
from .models import ProposalDefense, FinalDefense, DefenseCorrection


@admin.register(ProposalDefense)
class ProposalDefenseAdmin(admin.ModelAdmin):
    list_display  = ["proposal", "defense_date", "defense_time", "room", "result"]
    list_filter   = ["result"]
    search_fields = ["proposal__title"]
    readonly_fields = ["scheduled_at", "completed_at"]


@admin.register(FinalDefense)
class FinalDefenseAdmin(admin.ModelAdmin):
    list_display  = ["thesis", "defense_date", "defense_time", "room", "result", "final_approved"]
    list_filter   = ["result", "final_approved"]
    search_fields = ["thesis__title"]
    readonly_fields = ["scheduled_at", "completed_at", "final_approved_at"]


@admin.register(DefenseCorrection)
class DefenseCorrectionAdmin(admin.ModelAdmin):
    list_display = ["final_defense", "submitted_by", "internal_approved", "external_approved", "submitted_at"]
from django.contrib import admin
from .models import (
    ProposalDefense, FinalDefense, DefenseCorrection,
    DefenseCriterion, DefenseScore,
)


class DefenseScoreInline(admin.TabularInline):
    model = DefenseScore
    extra = 0
    readonly_fields = ["weighted_score"]
    fields = ["criterion", "examiner", "score", "weighted_score", "notes"]


@admin.register(ProposalDefense)
class ProposalDefenseAdmin(admin.ModelAdmin):
    list_display  = [
        "proposal", "defense_type", "defense_date",
        "defense_time", "room", "result",
    ]
    list_filter   = ["defense_type", "result"]
    search_fields = ["proposal__title", "proposal__student__email"]
    readonly_fields = ["scheduled_at"]
    inlines       = [DefenseScoreInline]


@admin.register(FinalDefense)
class FinalDefenseAdmin(admin.ModelAdmin):
    list_display  = [
        "thesis", "defense_date", "defense_time",
        "room", "result",
    ]
    list_filter   = ["result"]
    search_fields = ["thesis__title"]
    readonly_fields = ["scheduled_at"]
    inlines       = [DefenseScoreInline]


@admin.register(DefenseCorrection)
class DefenseCorrectionAdmin(admin.ModelAdmin):
    list_display  = [
        "final_defense", "submitted_at",
        "internal_approved", "external_approved",
    ]
    list_filter   = ["internal_approved", "external_approved"]
    readonly_fields = ["submitted_at"]


@admin.register(DefenseCriterion)
class DefenseCriterionAdmin(admin.ModelAdmin):
    list_display  = ["order", "name", "weight", "applies_to", "is_active"]
    list_filter   = ["applies_to", "is_active"]
    search_fields = ["name"]
    ordering      = ["order"]


@admin.register(DefenseScore)
class DefenseScoreAdmin(admin.ModelAdmin):
    list_display  = [
        "criterion", "examiner", "score",
        "weighted_score", "proposal_defense", "final_defense",
    ]
    list_filter   = ["criterion"]
    readonly_fields = ["weighted_score", "created_at", "updated_at"]
from django.contrib import admin
from .models import ResearchMilestone, ProgressNote


@admin.register(ResearchMilestone)
class ResearchMilestoneAdmin(admin.ModelAdmin):
    list_display  = ["student", "milestone_type", "status", "submitted_at", "approved_at"]
    list_filter   = ["milestone_type", "status"]
    search_fields = ["student__email", "student__first_name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(ProgressNote)
class ProgressNoteAdmin(admin.ModelAdmin):
    list_display = ["student", "author", "is_private", "created_at"]
    list_filter  = ["is_private"]
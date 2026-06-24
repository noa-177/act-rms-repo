from django.contrib import admin
from .models import Deadline, DeadlineSubmission


class DeadlineSubmissionInline(admin.TabularInline):
    model = DeadlineSubmission
    extra = 0
    readonly_fields = ["student", "status", "submitted_at", "admin_action"]


@admin.register(Deadline)
class DeadlineAdmin(admin.ModelAdmin):
    list_display  = ["title", "department", "deadline_type", "due_date", "is_active"]
    list_filter   = ["deadline_type", "department", "is_active"]
    search_fields = ["title"]
    inlines       = [DeadlineSubmissionInline]


@admin.register(DeadlineSubmission)
class DeadlineSubmissionAdmin(admin.ModelAdmin):
    list_display  = ["deadline", "student", "status", "admin_action", "submitted_at"]
    list_filter   = ["status", "admin_action"]
    search_fields = ["student__email", "deadline__title"]
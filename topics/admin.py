from django.contrib import admin
from .models import ResearchTopic


@admin.register(ResearchTopic)
class ResearchTopicAdmin(admin.ModelAdmin):
    list_display  = ["title", "student", "department", "status", "submitted_at"]
    list_filter   = ["status", "department"]
    search_fields = ["title", "student__email"]
    readonly_fields = ["submitted_at", "reviewed_at"]
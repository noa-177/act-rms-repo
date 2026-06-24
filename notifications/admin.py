from django.contrib import admin
from .models import Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display  = ["recipient", "notification_type", "title", "is_read", "priority", "created_at"]
    list_filter   = ["notification_type", "is_read", "priority"]
    search_fields = ["recipient__email", "title"]
    readonly_fields = ["created_at", "read_at"]


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ["user", "email_proposals", "email_defenses", "updated_at"]
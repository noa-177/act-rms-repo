from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, ActivityLog, PasswordResetOTP


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = [
        "email",
        "get_full_name",
        "role",
        "department",
        "is_approved",
        "is_active",
        "date_joined",
    ]
    list_filter = ["role", "is_approved", "is_active", "department"]
    search_fields = ["email", "username", "first_name", "last_name"]
    ordering = ["-date_joined"]

    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "ACT Profile",
            {
                "fields": (
                    "role",
                    "department",
                    "student_id",
                    "phone",
                    "bio",
                    "avatar",
                    "is_approved",
                )
            },
        ),
    )


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ["user", "action", "ip_address", "timestamp"]
    list_filter = ["action"]
    readonly_fields = [
        "user",
        "action",
        "ip_address",
        "user_agent",
        "object_id",
        "object_repr",
        "timestamp",
    ]


@admin.register(PasswordResetOTP)
class PasswordResetOTPAdmin(admin.ModelAdmin):
    list_display = ["user", "created_at", "used"]
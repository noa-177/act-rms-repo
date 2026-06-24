from django.db import models

# Create your models here.
"""
notifications/models.py
In-system notification model with type-based routing.
"""

from django.db import models
from django.conf import settings
from django.utils import timezone


class Notification(models.Model):

    class Type(models.TextChoices):
        # Account
        ACCOUNT_ACTIVATED       = "account_activated",      "Account Activated"
        ACCOUNT_APPROVED        = "account_approved",       "Account Approved"
        # Proposal
        PROPOSAL_SUBMITTED      = "proposal_submitted",     "Proposal Submitted"
        PROPOSAL_ASSIGNED       = "proposal_assigned",      "Proposal Assigned"
        PROPOSAL_REVIEWED       = "proposal_reviewed",      "Proposal Reviewed"
        PROPOSAL_APPROVED       = "proposal_approved",      "Proposal Approved"
        PROPOSAL_REVISION       = "proposal_revision",      "Proposal Needs Revision"
        # Defense
        DEFENSE_SCHEDULED       = "defense_scheduled",      "Defense Scheduled"
        DEFENSE_RESULT          = "defense_result",         "Defense Result"
        # Advisor
        ADVISOR_ASSIGNED        = "advisor_assigned",       "Advisor Assigned"
        ADVISOR_COMMENT         = "advisor_comment",        "Advisor Comment"
        ADVISOR_CLEARANCE       = "advisor_clearance",      "Advisor Clearance Given"
        # Milestone
        MILESTONE_SUBMITTED     = "milestone_submitted",    "Milestone Submitted"
        MILESTONE_REVIEWED      = "milestone_reviewed",     "Milestone Reviewed"
        # Plagiarism
        PLAGIARISM_RESULT       = "plagiarism_result",      "Plagiarism Check Result"
        PLAGIARISM_FLAGGED      = "plagiarism_flagged",     "Plagiarism Flagged"
        # Repository
        THESIS_PUBLISHED        = "thesis_published",       "Thesis Published"
        THESIS_APPROVED         = "thesis_approved",        "Thesis Approved"
        THESIS_REJECTED         = "thesis_rejected",        "Thesis Rejected"
        # Reminders
        DEADLINE_REMINDER       = "deadline_reminder",      "Deadline Reminder"
        # General
        GENERAL                 = "general",                "General"

    class Priority(models.TextChoices):
        LOW     = "low",    "Low"
        NORMAL  = "normal", "Normal"
        HIGH    = "high",   "High"
        URGENT  = "urgent", "Urgent"

    recipient           = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type   = models.CharField(
        max_length=40, choices=Type.choices,
        default=Type.GENERAL, db_index=True
    )
    title               = models.CharField(max_length=255)
    message             = models.TextField()
    priority            = models.CharField(
        max_length=10, choices=Priority.choices,
        default=Priority.NORMAL
    )
    is_read             = models.BooleanField(default=False, db_index=True)
    link                = models.CharField(max_length=500, blank=True)
    created_at          = models.DateTimeField(auto_now_add=True)
    read_at             = models.DateTimeField(null=True, blank=True)

    # Optional: link to a related object
    object_id           = models.PositiveIntegerField(null=True, blank=True)
    object_repr         = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes  = [
            models.Index(fields=["recipient", "-created_at"]),
            models.Index(fields=["recipient", "is_read"]),
        ]
        verbose_name        = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return f"[{self.get_notification_type_display()}] → {self.recipient} | {self.title}"

    def mark_read(self):
        if not self.is_read:
            self.is_read    = True
            self.read_at    = timezone.now()
            self.save(update_fields=["is_read", "read_at"])

    @property
    def icon(self):
        icons = {
            "account_activated":    "bi-person-check-fill text-success",
            "account_approved":     "bi-shield-check text-success",
            "proposal_submitted":   "bi-file-earmark-text text-primary",
            "proposal_reviewed":    "bi-chat-left-text text-info",
            "proposal_approved":    "bi-check-circle text-success",
            "proposal_revision":    "bi-arrow-repeat text-warning",
            "defense_scheduled":    "bi-calendar-event text-primary",
            "defense_result":       "bi-trophy text-warning",
            "advisor_assigned":     "bi-person-badge text-primary",
            "advisor_comment":      "bi-chat-quote text-info",
            "plagiarism_result":    "bi-shield-check text-info",
            "plagiarism_flagged":   "bi-shield-exclamation text-danger",
            "thesis_published":     "bi-journal-check text-success",
            "thesis_approved":      "bi-check-circle-fill text-success",
            "thesis_rejected":      "bi-x-circle text-danger",
            "deadline_reminder":    "bi-clock-history text-warning",
            "milestone_reviewed":   "bi-flag-fill text-primary",
        }
        return icons.get(self.notification_type, "bi-bell text-secondary")

    @property
    def priority_color(self):
        return {
            "low":    "secondary",
            "normal": "primary",
            "high":   "warning",
            "urgent": "danger",
        }.get(self.priority, "primary")


class NotificationPreference(models.Model):
    """
    Per-user notification preferences —
    which types they want via email vs in-system.
    """
    user                = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_prefs"
    )
    # Email preferences
    email_proposals     = models.BooleanField(default=True)
    email_defenses      = models.BooleanField(default=True)
    email_advisors      = models.BooleanField(default=True)
    email_plagiarism    = models.BooleanField(default=True)
    email_reminders     = models.BooleanField(default=True)
    email_general       = models.BooleanField(default=True)
    # System preferences
    system_proposals    = models.BooleanField(default=True)
    system_defenses     = models.BooleanField(default=True)
    system_advisors     = models.BooleanField(default=True)
    system_plagiarism   = models.BooleanField(default=True)
    system_reminders    = models.BooleanField(default=True)
    system_general      = models.BooleanField(default=True)

    updated_at          = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Notification preferences for {self.user.email}"
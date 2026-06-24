"""
deadlines/models.py
Admin-defined deadlines per department, with automatic
7/3/1-day reminders and per-student submission status tracking
(On Time / Late / Missed) plus admin override actions.
"""

from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Deadline(models.Model):
    """
    A single deadline defined by an admin for a specific department.
    """

    class DeadlineType(models.TextChoices):
        PROPOSAL              = "proposal",              _("Proposal Deadline")
        PROGRESS_REPORT       = "progress_report",        _("Progress Report Deadline")
        THESIS_SUBMISSION     = "thesis_submission",       _("Thesis Submission Deadline")
        DEFENSE_REGISTRATION  = "defense_registration",    _("Defense Registration Deadline")

    department      = models.ForeignKey(
        "repository.Department",
        on_delete=models.CASCADE,
        related_name="deadlines",
    )
    deadline_type   = models.CharField(
        max_length=30, choices=DeadlineType.choices, db_index=True
    )
    title           = models.CharField(max_length=200)
    description     = models.TextField(blank=True)
    due_date        = models.DateTimeField()
    academic_year   = models.CharField(
        max_length=20, blank=True,
        help_text="e.g. 2025/2026"
    )
    is_active       = models.BooleanField(default=True)

    created_by      = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, related_name="created_deadlines",
    )
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    # Reminder dispatch flags — prevent duplicate sends
    reminder_7_sent = models.BooleanField(default=False)
    reminder_3_sent = models.BooleanField(default=False)
    reminder_1_sent = models.BooleanField(default=False)

    class Meta:
        ordering            = ["-due_date"]
        verbose_name        = "Deadline"
        verbose_name_plural = "Deadlines"
        indexes             = [
            models.Index(fields=["department", "deadline_type", "is_active"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.department.code} — {self.due_date:%Y-%m-%d}"

    @property
    def is_past_due(self):
        return timezone.now() > self.due_date

    @property
    def days_remaining(self):
        delta = self.due_date - timezone.now()
        return delta.days

    @property
    def status_label(self):
        if self.is_past_due:
            return "Closed"
        days = self.days_remaining
        if days <= 1:
            return "Due Tomorrow" if days == 1 else "Due Today"
        if days <= 3:
            return "Closing Soon"
        return "Open"

    @property
    def status_color(self):
        if self.is_past_due:
            return "secondary"
        days = self.days_remaining
        if days <= 1:
            return "danger"
        if days <= 3:
            return "warning"
        return "success"


class DeadlineSubmission(models.Model):
    """
    Per-student tracking row for a given Deadline.
    Auto-created for every student in the deadline's department,
    then updated as the student actually submits the related item
    (or left as missed once the due date passes with no submission).
    """

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")          # due date not yet reached, no submission
        ON_TIME = "on_time", _("On Time")
        LATE    = "late",    _("Late Submission")
        MISSED  = "missed",  _("Missed Deadline")

    class AdminAction(models.TextChoices):
        NONE          = "none",          _("No Action")
        ACCEPTED_LATE = "accepted_late", _("Late Submission Accepted")
        REJECTED      = "rejected",      _("Submission Rejected")
        EXTENDED      = "extended",      _("Deadline Extended for Student")

    deadline        = models.ForeignKey(
        Deadline, on_delete=models.CASCADE, related_name="submissions"
    )
    student         = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="deadline_submissions",
        limit_choices_to={"role": "student"},
    )
    status          = models.CharField(
        max_length=15, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    submitted_at    = models.DateTimeField(null=True, blank=True)

    admin_action    = models.CharField(
        max_length=15, choices=AdminAction.choices, default=AdminAction.NONE
    )
    admin_notes     = models.TextField(blank=True)
    extended_date   = models.DateTimeField(
        null=True, blank=True,
        help_text="Individual extension granted to this student"
    )
    reviewed_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="reviewed_deadline_submissions",
    )
    reviewed_at     = models.DateTimeField(null=True, blank=True)

    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together     = [("deadline", "student")]
        ordering            = ["deadline", "student"]
        verbose_name        = "Deadline Submission"
        verbose_name_plural = "Deadline Submissions"

    def __str__(self):
        return f"{self.student.get_full_name()} — {self.deadline.title} — {self.get_status_display()}"

    @property
    def effective_due_date(self):
        """The deadline this student is actually held to (extended if applicable)."""
        return self.extended_date or self.deadline.due_date

    @property
    def status_color(self):
        return {
            "pending": "secondary",
            "on_time": "success",
            "late":    "warning",
            "missed":  "danger",
        }.get(self.status, "secondary")
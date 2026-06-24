"""
progress/models.py
Milestone-based progress tracking for research students.
Tracks chapter submissions, progress reports, and key events.
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _


class ResearchMilestone(models.Model):
    """
    Defines available milestone types in the research lifecycle.
    Ordered by sequence — each student gets their own instance.
    """

    class MilestoneType(models.TextChoices):
        PROPOSAL_APPROVED       = "proposal_approved",       _("Proposal Approved")
        CHAPTER_1               = "chapter_1",               _("Chapter 1 Submitted")
        CHAPTER_2               = "chapter_2",               _("Chapter 2 Submitted")
        CHAPTER_3               = "chapter_3",               _("Chapter 3 Submitted")
        PROGRESS_REPORT_1       = "progress_report_1",       _("Progress Report 1")
        PROGRESS_REPORT_2       = "progress_report_2",       _("Progress Report 2")
        FINAL_THESIS_SUBMITTED  = "final_thesis_submitted",  _("Final Thesis Submitted")
        PLAGIARISM_CLEARED      = "plagiarism_cleared",      _("Plagiarism Check Cleared")
        DEFENSE_COMPLETED       = "defense_completed",       _("Final Defense Completed")
        FINAL_APPROVED          = "final_approved",          _("Final Approval")

    class Status(models.TextChoices):
        PENDING             = "pending",            _("Pending")
        SUBMITTED           = "submitted",          _("Submitted")
        UNDER_REVIEW        = "under_review",       _("Under Review")
        APPROVED            = "approved",           _("Approved")
        REVISION_REQUIRED   = "revision_required",  _("Revision Required")

    student         = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="milestones",
        limit_choices_to={"role": "student"},
    )
    milestone_type  = models.CharField(
        max_length=30,
        choices=MilestoneType.choices,
        db_index=True,
    )
    status          = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    # File attachment (optional for milestone evidence)
    file            = models.FileField(
        upload_to="milestones/",
        null=True, blank=True,
        max_length=500,
    )
    file_size       = models.PositiveIntegerField(default=0)

    # Dates
    due_date        = models.DateField(null=True, blank=True)
    submitted_at    = models.DateTimeField(null=True, blank=True)
    approved_at     = models.DateTimeField(null=True, blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    # Review
    reviewer        = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="reviewed_milestones",
    )
    reviewer_comments = models.TextField(blank=True)
    student_notes     = models.TextField(blank=True)

    class Meta:
        unique_together     = [("student", "milestone_type")]
        ordering            = ["milestone_type"]
        verbose_name        = "Research Milestone"
        verbose_name_plural = "Research Milestones"

    def __str__(self):
        return (
            f"{self.student.get_full_name()} — "
            f"{self.get_milestone_type_display()} "
            f"[{self.get_status_display()}]"
        )

    @property
    def is_overdue(self):
        from django.utils import timezone
        if self.due_date and self.status == self.Status.PENDING:
            return self.due_date < timezone.now().date()
        return False

    @property
    def status_color(self):
        return {
            "pending":          "secondary",
            "submitted":        "primary",
            "under_review":     "info",
            "approved":         "success",
            "revision_required": "warning",
        }.get(self.status, "secondary")

    @property
    def status_icon(self):
        return {
            "pending":          "bi-clock",
            "submitted":        "bi-upload",
            "under_review":     "bi-eye",
            "approved":         "bi-check-circle-fill",
            "revision_required": "bi-arrow-repeat",
        }.get(self.status, "bi-circle")

    @property
    def sequence(self):
        """Return display order for timeline."""
        order = [
            "proposal_approved",
            "chapter_1",
            "chapter_2",
            "chapter_3",
            "progress_report_1",
            "progress_report_2",
            "final_thesis_submitted",
            "plagiarism_cleared",
            "defense_completed",
            "final_approved",
        ]
        try:
            return order.index(self.milestone_type) + 1
        except ValueError:
            return 99

    @property
    def file_size_mb(self):
        return round(self.file_size / (1024 * 1024), 2) if self.file_size else 0


class ProgressNote(models.Model):
    """
    Advisor or coordinator notes on student progress.
    Creates a communication log between advisor and student.
    """
    student     = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="progress_notes",
    )
    author      = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="written_progress_notes",
    )
    milestone   = models.ForeignKey(
        ResearchMilestone,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="notes",
    )
    content     = models.TextField()
    is_private  = models.BooleanField(
        default=False,
        help_text="Private notes visible only to advisor and admin"
    )
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Note by {self.author.get_full_name()} for {self.student.get_full_name()}"
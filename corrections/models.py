"""
corrections/models.py
Structured, per-item tracking of required corrections raised by
examiners or advisors during proposal review.

Workflow per item:
    PENDING -> (student responds) -> ADDRESSED -> (reviewer verifies) -> VERIFIED
                                                  -> (reviewer rejects) -> PENDING (reopened)

Every status change is recorded in CorrectionHistoryLog for a full audit trail.
"""

from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class CorrectionItem(models.Model):

    class Status(models.TextChoices):
        PENDING   = "pending",   _("Pending")
        ADDRESSED = "addressed", _("Addressed")
        VERIFIED  = "verified",  _("Verified")

    class RaisedByRole(models.TextChoices):
        ADVISOR  = "advisor",  _("Advisor")
        EXAMINER = "examiner", _("Examiner")

    proposal = models.ForeignKey(
        "proposals.Proposal",
        on_delete=models.CASCADE,
        related_name="correction_items",
    )

    # Exactly one of these is set — whichever review raised this item
    proposal_review = models.ForeignKey(
        "proposals.ProposalReview",
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="correction_items",
    )
    advisor_review = models.ForeignKey(
        "proposals.AdvisorReview",
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="correction_items",
    )

    raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="correction_items_raised",
    )
    raised_by_role = models.CharField(max_length=10, choices=RaisedByRole.choices)

    order = models.PositiveSmallIntegerField(default=1)
    description = models.TextField(help_text="The specific correction the student must address")

    status = models.CharField(
        max_length=15, choices=Status.choices,
        default=Status.PENDING, db_index=True,
    )

    student_response = models.TextField(
        blank=True,
        help_text="Student's explanation of how this was addressed"
    )
    addressed_at = models.DateTimeField(null=True, blank=True)

    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="correction_items_verified",
    )
    verification_notes = models.TextField(blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["proposal", "order", "created_at"]
        verbose_name = "Correction Item"
        verbose_name_plural = "Correction Items"
        indexes = [
            models.Index(fields=["proposal", "status"]),
        ]

    def __str__(self):
        return f"#{self.order} [{self.get_status_display()}] {self.description[:50]}"

    @property
    def status_color(self):
        return {
            "pending":   "warning",
            "addressed": "info",
            "verified":  "success",
        }.get(self.status, "secondary")

    @property
    def status_icon(self):
        return {
            "pending":   "bi-hourglass-split",
            "addressed": "bi-chat-left-text",
            "verified":  "bi-check-circle-fill",
        }.get(self.status, "bi-circle")

    @property
    def source_label(self):
        if self.proposal_review:
            return f"Examiner Review — {self.proposal_review.examiner.get_full_name()}"
        if self.advisor_review:
            return f"Advisor Review — {self.advisor_review.advisor.get_full_name()}"
        return self.raised_by.get_full_name() if self.raised_by else "Unknown"

    def log_change(self, previous_status, new_status, changed_by, notes=""):
        CorrectionHistoryLog.objects.create(
            correction_item=self,
            previous_status=previous_status,
            new_status=new_status,
            changed_by=changed_by,
            notes=notes,
        )

    def mark_addressed(self, student_response, user):
        previous = self.status
        self.status = self.Status.ADDRESSED
        self.student_response = student_response
        self.addressed_at = timezone.now()
        self.save()
        self.log_change(previous, self.status, user, notes="Student submitted response")

    def mark_verified(self, user, notes=""):
        previous = self.status
        self.status = self.Status.VERIFIED
        self.verified_by = user
        self.verification_notes = notes
        self.verified_at = timezone.now()
        self.save()
        self.log_change(previous, self.status, user, notes=notes)

    def reopen(self, user, notes=""):
        """Reviewer is not satisfied — send back to PENDING."""
        previous = self.status
        self.status = self.Status.PENDING
        self.verification_notes = notes
        self.verified_by = user
        self.verified_at = timezone.now()
        self.save()
        self.log_change(
            previous, self.status, user,
            notes=notes or "Reopened — not satisfactorily addressed"
        )


class CorrectionHistoryLog(models.Model):
    """Immutable audit trail entry for every status change on a CorrectionItem."""

    correction_item = models.ForeignKey(
        CorrectionItem, on_delete=models.CASCADE, related_name="history"
    )
    previous_status = models.CharField(max_length=15)
    new_status = models.CharField(max_length=15)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    notes = models.TextField(blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["changed_at"]
        verbose_name = "Correction History Entry"
        verbose_name_plural = "Correction History"

    def __str__(self):
        return f"{self.correction_item} : {self.previous_status} -> {self.new_status}"
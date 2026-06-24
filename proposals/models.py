"""
proposals/models.py
Full proposal lifecycle — submission, versioning,
advisor gatekeeping, examiner assignment, review,
comments, approval workflow.
"""

import os
from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.urls import reverse


def proposal_upload_path(instance, filename):
    import uuid
    ext = os.path.splitext(filename)[1].lower()
    safe_name = uuid.uuid4().hex + ext
    try:
        student_id = instance.proposal.student.pk
        version_number = instance.version_number or 1
    except Exception:
        student_id = "unknown"
        version_number = 1
    return os.path.join(
        "proposals",
        f"student_{student_id}",
        f"v{version_number}_{safe_name}"
    )


# ---------------------------------------------------------------------------
# Proposal
# ---------------------------------------------------------------------------

class Proposal(models.Model):

    class Status(models.TextChoices):
        DRAFT                     = "draft",                     _("Draft")
        SUBMITTED_TO_ADVISOR      = "submitted_to_advisor",       _("Submitted to Advisor")
        ADVISOR_REVISION_REQUIRED = "advisor_revision_required",  _("Advisor Revision Required")
        ADVISOR_APPROVED          = "advisor_approved",           _("Forwarded to Examiners")
        UNDER_REVIEW              = "under_review",               _("Under Examiner Review")
        REVISION_REQUIRED         = "revision_required",          _("Examiner Revision Required")
        RESUBMITTED               = "resubmitted",                _("Resubmitted")
        APPROVED                  = "approved",                   _("Approved")
        REJECTED                  = "rejected",                   _("Rejected")
        # Legacy value — kept so old rows created before this update don't break
        SUBMITTED                 = "submitted",                  _("Submitted (legacy)")

    # Core
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="proposals",
        limit_choices_to={"role": "student"},
    )
    title = models.CharField(max_length=500)
    abstract = models.TextField()
    research_area = models.CharField(max_length=200, blank=True)
    keywords = models.CharField(
        max_length=500, blank=True,
        help_text="Comma-separated keywords"
    )
    department = models.ForeignKey(
        "repository.Department",
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    # Examiner assignment
    examiners = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="ProposalExaminerAssignment",
        through_fields=("proposal", "examiner"),
        related_name="assigned_proposals",
        blank=True,
    )

    # Advisor — assigned automatically at submission time
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="advised_proposals",
        limit_choices_to={"role": "advisor"},
    )

    # Cached extracted text — used for plagiarism comparisons
    extracted_text = models.TextField(blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    admin_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Proposal"
        verbose_name_plural = "Proposals"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["student"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.student.get_full_name()}"

    def get_absolute_url(self):
        return reverse("proposals:detail", kwargs={"pk": self.pk})

    # ------------------------------------------------------------------
    # Version helpers
    # ------------------------------------------------------------------
    @property
    def current_version(self):
        return self.versions.order_by("-version_number").first()

    @property
    def version_count(self):
        return self.versions.count()

    @property
    def latest_version_number(self):
        last = self.versions.order_by("-version_number").first()
        return last.version_number if last else 0

    # ------------------------------------------------------------------
    # Workflow stage helpers
    # ------------------------------------------------------------------
    @property
    def is_with_advisor(self):
        return self.status in [
            self.Status.SUBMITTED_TO_ADVISOR,
            self.Status.ADVISOR_REVISION_REQUIRED,
        ]

    @property
    def is_with_examiners(self):
        return self.status in [
            self.Status.ADVISOR_APPROVED,
            self.Status.UNDER_REVIEW,
            self.Status.REVISION_REQUIRED,
            self.Status.RESUBMITTED,
        ]

    @property
    def all_examiners_reviewed(self):
        assignments = self.examiner_assignments.filter(is_active=True)
        if not assignments.exists():
            return False
        return all(a.has_reviewed for a in assignments)

    @property
    def keyword_list(self):
        return [k.strip() for k in self.keywords.split(",") if k.strip()]

    # ------------------------------------------------------------------
    # Plagiarism helpers
    # ------------------------------------------------------------------
    @property
    def proposal_plagiarism_report(self):
        return self.plagiarism_reports.order_by("-checked_at").first()

    @property
    def proposal_plagiarism_score(self):
        report = self.proposal_plagiarism_report
        return report.similarity_score if report else None


class ProposalVersion(models.Model):
    """
    Each submission creates a new version.
    Previous versions are NEVER overwritten — full history is kept.
    """
    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveSmallIntegerField()
    file = models.FileField(
        upload_to=proposal_upload_path,
        max_length=500,
    )
    file_size = models.PositiveIntegerField(default=0)
    file_type = models.CharField(max_length=10, blank=True)
    change_summary = models.TextField(
        blank=True,
        help_text="What was changed in this version?"
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    is_current = models.BooleanField(default=True)

    class Meta:
        ordering = ["-version_number"]
        unique_together = [("proposal", "version_number")]
        verbose_name = "Proposal Version"
        verbose_name_plural = "Proposal Versions"

    def __str__(self):
        return f"{self.proposal.title[:40]} — v{self.version_number}"

    @property
    def file_size_mb(self):
        return round(self.file_size / (1024 * 1024), 2)

    def save(self, *args, **kwargs):
        if self.is_current:
            ProposalVersion.objects.filter(
                proposal=self.proposal
            ).exclude(pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Advisor Review (gatekeeper — runs BEFORE examiners ever see the proposal)
# ---------------------------------------------------------------------------

class AdvisorReview(models.Model):
    """
    Advisor's gatekeeper review. Separate from ProposalReview (examiners).
    """

    class Decision(models.TextChoices):
        APPROVED = "approved", _("Approved — Forward to Examiners")
        REVISION_REQUIRED = "revision_required", _("Revision Required")

    proposal = models.ForeignKey(
        Proposal, on_delete=models.CASCADE, related_name="advisor_reviews"
    )
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="advisor_proposal_reviews"
    )
    version = models.ForeignKey(
        ProposalVersion, on_delete=models.CASCADE, related_name="advisor_reviews"
    )
    decision = models.CharField(max_length=25, choices=Decision.choices)
    comments = models.TextField(help_text="Feedback for the student")
    plagiarism_acknowledged = models.BooleanField(
        default=False,
        help_text="Advisor confirms they reviewed the plagiarism report"
    )
    reviewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-reviewed_at"]
        verbose_name = "Advisor Review"
        verbose_name_plural = "Advisor Reviews"

    def __str__(self):
        return f"Advisor review by {self.advisor.get_full_name()} — {self.proposal.title[:40]}"


# ---------------------------------------------------------------------------
# Examiner Assignment
# ---------------------------------------------------------------------------

class ProposalExaminerAssignment(models.Model):

    class Decision(models.TextChoices):
        PENDING = "pending", _("Pending")
        APPROVED = "approved", _("Approved")
        REVISION_REQUIRED = "revision_required", _("Revision Required")
        REJECTED = "rejected", _("Rejected")

    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="examiner_assignments",
    )
    examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="proposal_assignments",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="assignments_made",
    )
    is_active = models.BooleanField(default=True)
    has_reviewed = models.BooleanField(default=False)
    decision = models.CharField(
        max_length=25,
        choices=Decision.choices,
        default=Decision.PENDING,
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    deadline = models.DateField(
        null=True, blank=True,
        help_text="Deadline for submitting review"
    )

    class Meta:
        unique_together = [("proposal", "examiner")]
        verbose_name = "Examiner Assignment"
        verbose_name_plural = "Examiner Assignments"

    def __str__(self):
        return (
            f"{self.examiner.get_full_name()} → "
            f"{self.proposal.title[:40]}"
        )


# ---------------------------------------------------------------------------
# Examiner Review
# ---------------------------------------------------------------------------

class ProposalReview(models.Model):

    class Recommendation(models.TextChoices):
        APPROVED = "approved", _("Approved")
        MINOR_REVISION = "minor_revision", _("Minor Revision")
        MAJOR_REVISION = "major_revision", _("Major Revision")
        REJECTED = "rejected", _("Rejected")

    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    version = models.ForeignKey(
        ProposalVersion,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="proposal_reviews",
    )
    recommendation = models.CharField(
        max_length=25,
        choices=Recommendation.choices,
    )

    summary_comments = models.TextField(help_text="Overall summary of the proposal")
    strengths = models.TextField(blank=True, help_text="What is done well?")
    weaknesses = models.TextField(blank=True, help_text="Areas that need improvement")
    required_corrections = models.TextField(
        blank=True,
        help_text="Specific corrections the student MUST make"
    )
    optional_suggestions = models.TextField(
        blank=True,
        help_text="Optional suggestions for improvement"
    )
    score = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="Score out of 100 (optional)"
    )

    corrections_verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_notes = models.TextField(blank=True)

    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-submitted_at"]
        verbose_name = "Proposal Review"
        verbose_name_plural = "Proposal Reviews"
        unique_together = [("proposal", "version", "examiner")]

    def __str__(self):
        return (
            f"Review by {self.examiner.get_full_name()} — "
            f"{self.proposal.title[:40]} v{self.version.version_number}"
        )


# ---------------------------------------------------------------------------
# Proposal Comment
# ---------------------------------------------------------------------------

class ProposalComment(models.Model):
    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="proposal_comments",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="replies",
    )
    content = models.TextField()
    is_private = models.BooleanField(
        default=False,
        help_text="Private comments visible only to examiners and admin"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Proposal Comment"

    def __str__(self):
        return f"Comment by {self.author.get_full_name()} on {self.proposal.title[:40]}"

    @property
    def is_reply(self):
        return self.parent is not None
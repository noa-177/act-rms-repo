"""
plagiarism/models.py
Data models for plagiarism detection results and match details.
Supports checks for both Thesis documents and Proposal documents,
and matches against either Theses or other Proposals.
"""

from django.db import models
from django.conf import settings


class PlagiarismReport(models.Model):
    """
    Overall plagiarism scan result — for either a Thesis OR a Proposal.
    Exactly one of `thesis` / `proposal` should be set.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    thesis = models.ForeignKey(
        "repository.Thesis",
        on_delete=models.CASCADE,
        related_name="plagiarism_reports",
        null=True,
        blank=True,
    )
    proposal = models.ForeignKey(
        "proposals.Proposal",
        on_delete=models.CASCADE,
        related_name="plagiarism_reports",
        null=True,
        blank=True,
    )
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )
    similarity_score = models.FloatField(default=0.0, help_text="Overall similarity % (0–100)")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    is_flagged = models.BooleanField(default=False, db_index=True)
    documents_compared = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    checked_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-checked_at"]
        verbose_name = "Plagiarism Report"
        verbose_name_plural = "Plagiarism Reports"

    def __str__(self):
        return f"Report for '{self.subject_title[:50]}' — {self.similarity_score:.1f}%"

    @property
    def subject_title(self):
        if self.thesis:
            return self.thesis.title
        if self.proposal:
            return self.proposal.title
        return "Unknown"

    @property
    def subject_owner(self):
        """The student who owns the document this report was run on."""
        if self.thesis:
            return self.thesis.uploaded_by
        if self.proposal:
            return self.proposal.student
        return None

    @property
    def subject_type(self):
        if self.thesis:
            return "Thesis"
        if self.proposal:
            return "Proposal"
        return "Unknown"

    @property
    def subject_url(self):
        if self.thesis:
            return self.thesis.get_absolute_url()
        if self.proposal:
            return self.proposal.get_absolute_url()
        return "#"

    @property
    def score_color(self):
        if self.similarity_score >= 30:
            return "danger"
        elif self.similarity_score >= 15:
            return "warning"
        return "success"

    @property
    def score_label(self):
        if self.similarity_score >= 30:
            return "Revision Required"
        elif self.similarity_score >= 15:
            return "Needs Review"
        return "Acceptable"

    @property
    def is_high_risk(self):
        return self.similarity_score >= 30


class PlagiarismMatch(models.Model):
    """
    Individual match between the checked document and ANOTHER document —
    which can be either a Thesis OR a Proposal (exactly one set).
    """
    report = models.ForeignKey(PlagiarismReport, on_delete=models.CASCADE, related_name="matches")

    matched_thesis = models.ForeignKey(
        "repository.Thesis",
        on_delete=models.CASCADE,
        related_name="matched_in",
        null=True,
        blank=True,
    )
    matched_proposal = models.ForeignKey(
        "proposals.Proposal",
        on_delete=models.CASCADE,
        related_name="matched_in",
        null=True,
        blank=True,
    )

    cosine_similarity = models.FloatField(default=0.0)
    ngram_similarity = models.FloatField(default=0.0)
    overall_similarity = models.FloatField(default=0.0)

    source_fragment = models.TextField(blank=True, help_text="Text from checked document")
    matched_fragment = models.TextField(blank=True, help_text="Text from the matched document")

    class Meta:
        ordering = ["-overall_similarity"]
        verbose_name = "Plagiarism Match"
        verbose_name_plural = "Plagiarism Matches"

    def __str__(self):
        return (
            f"{self.report.subject_title[:30]} ↔ "
            f"{self.matched_title[:30]} — {self.overall_similarity:.1f}%"
        )

    @property
    def matched_title(self):
        if self.matched_thesis:
            return self.matched_thesis.title
        if self.matched_proposal:
            return self.matched_proposal.title
        return "Unknown"

    @property
    def matched_type(self):
        if self.matched_thesis:
            return "Thesis"
        if self.matched_proposal:
            return "Proposal"
        return "Unknown"

    @property
    def matched_owner(self):
        """The student who owns the matched document."""
        if self.matched_thesis:
            return self.matched_thesis.uploaded_by
        if self.matched_proposal:
            return self.matched_proposal.student
        return None

    @property
    def matched_url(self):
        if self.matched_thesis:
            return self.matched_thesis.get_absolute_url()
        if self.matched_proposal:
            return self.matched_proposal.get_absolute_url()
        return "#"

    @property
    def matched_department(self):
        if self.matched_thesis and self.matched_thesis.department:
            return self.matched_thesis.department
        if self.matched_proposal and self.matched_proposal.department:
            return self.matched_proposal.department
        return None

    @property
    def risk_color(self):
        if self.overall_similarity >= 30:
            return "danger"
        elif self.overall_similarity >= 15:
            return "warning"
        return "success"
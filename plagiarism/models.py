"""
plagiarism/models.py
Data models for plagiarism detection results and match details.
Supports checks for both Thesis documents and Proposal documents.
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
        """Works whether this report belongs to a thesis or a proposal."""
        if self.thesis:
            return self.thesis.title
        if self.proposal:
            return self.proposal.title
        return "Unknown"

    @property
    def subject_type(self):
        if self.thesis:
            return "Thesis"
        if self.proposal:
            return "Proposal"
        return "Unknown"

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


class PlagiarismMatch(models.Model):
    """
    Individual match between the checked document and another THESIS
    already stored in the repository.
    """
    report = models.ForeignKey(PlagiarismReport, on_delete=models.CASCADE, related_name="matches")
    matched_thesis = models.ForeignKey(
        "repository.Thesis",
        on_delete=models.CASCADE,
        related_name="matched_in",
    )
    cosine_similarity = models.FloatField(default=0.0)
    ngram_similarity = models.FloatField(default=0.0)
    overall_similarity = models.FloatField(default=0.0)

    source_fragment = models.TextField(blank=True, help_text="Text from checked document")
    matched_fragment = models.TextField(blank=True, help_text="Text from matched thesis")

    class Meta:
        ordering = ["-overall_similarity"]
        verbose_name = "Plagiarism Match"
        verbose_name_plural = "Plagiarism Matches"

    def __str__(self):
        return (
            f"{self.report.subject_title[:30]} ↔ "
            f"{self.matched_thesis.title[:30]} — {self.overall_similarity:.1f}%"
        )

    @property
    def risk_color(self):
        if self.overall_similarity >= 30:
            return "danger"
        elif self.overall_similarity >= 15:
            return "warning"
        return "success"
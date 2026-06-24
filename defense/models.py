"""
defense/models.py
Proposal Defense and Final Thesis Defense management.
Stores schedule, examiners, scores, questions, and results.
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _


# ---------------------------------------------------------------------------
# Proposal Defense
# ---------------------------------------------------------------------------

class ProposalDefense(models.Model):
    """
    Scheduled defense session for a research proposal.
    Administered after proposal is approved by examiners.
    """

    class Result(models.TextChoices):
        PENDING              = "pending",              _("Pending")
        PASS                 = "pass",                 _("Pass")
        PASS_WITH_CORRECTIONS = "pass_with_corrections", _("Pass with Corrections")
        MAJOR_REVISION       = "major_revision",       _("Major Revision")
        FAIL                 = "fail",                 _("Fail")

    proposal    = models.OneToOneField(
        "proposals.Proposal",
        on_delete=models.CASCADE,
        related_name="defense",
    )

    # Schedule
    defense_date    = models.DateField()
    defense_time    = models.TimeField()
    room            = models.CharField(max_length=100)
    venue_notes     = models.TextField(blank=True)

    # Examiners
    internal_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="internal_proposal_defenses",
        limit_choices_to={"role": "internal_examiner"},
    )
    external_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="external_proposal_defenses",
        limit_choices_to={"role": "external_examiner"},
    )
    chairperson = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="chaired_proposal_defenses",
    )

    # Scheduling meta
    scheduled_by    = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="scheduled_proposal_defenses",
    )
    scheduled_at    = models.DateTimeField(auto_now_add=True)
    notification_sent = models.BooleanField(default=False)

    # Results (filled after defense)
    result              = models.CharField(
        max_length=30,
        choices=Result.choices,
        default=Result.PENDING,
        db_index=True,
    )
    score               = models.FloatField(
        null=True, blank=True,
        help_text="Score out of 100"
    )
    questions_asked     = models.TextField(
        blank=True,
        help_text="Questions asked during defense"
    )
    examiner_comments   = models.TextField(blank=True)
    corrections_required = models.TextField(blank=True)
    completed_at        = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name        = "Proposal Defense"
        verbose_name_plural = "Proposal Defenses"
        ordering            = ["-defense_date", "-defense_time"]

    def __str__(self):
        return (
            f"Defense: {self.proposal.title[:40]} "
            f"— {self.defense_date} {self.defense_time}"
        )

    @property
    def is_completed(self):
        return self.result != self.Result.PENDING

    @property
    def result_color(self):
        return {
            "pass":                  "success",
            "pass_with_corrections": "warning",
            "major_revision":        "info",
            "fail":                  "danger",
            "pending":               "secondary",
        }.get(self.result, "secondary")


# ---------------------------------------------------------------------------
# Final Thesis Defense
# ---------------------------------------------------------------------------

class FinalDefense(models.Model):
    """
    Final thesis defense scheduled after all progress milestones
    are completed and advisor gives clearance.
    """

    class Result(models.TextChoices):
        PENDING              = "pending",              _("Pending")
        PASS                 = "pass",                 _("Pass")
        PASS_WITH_CORRECTIONS = "pass_with_corrections", _("Pass with Corrections")
        FAIL                 = "fail",                 _("Fail")

    thesis  = models.OneToOneField(
        "repository.Thesis",
        on_delete=models.CASCADE,
        related_name="final_defense",
    )

    # Schedule
    defense_date    = models.DateField()
    defense_time    = models.TimeField()
    room            = models.CharField(max_length=100)
    venue_notes     = models.TextField(blank=True)

    # Examiners
    internal_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="internal_final_defenses",
        limit_choices_to={"role": "internal_examiner"},
    )
    external_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="external_final_defenses",
        limit_choices_to={"role": "external_examiner"},
    )
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="advised_final_defenses",
    )

    # Scheduling meta
    scheduled_by      = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="scheduled_final_defenses",
    )
    scheduled_at        = models.DateTimeField(auto_now_add=True)
    notification_sent   = models.BooleanField(default=False)

    # Results
    result              = models.CharField(
        max_length=30,
        choices=Result.choices,
        default=Result.PENDING,
        db_index=True,
    )
    score               = models.FloatField(null=True, blank=True)
    grade               = models.CharField(max_length=5, blank=True)
    questions_asked     = models.TextField(blank=True)
    examiner_comments   = models.TextField(blank=True)
    corrections_required = models.TextField(blank=True)
    recommendation      = models.TextField(blank=True)
    completed_at        = models.DateTimeField(null=True, blank=True)

    # Post-defense correction tracking
    corrections_submitted   = models.BooleanField(default=False)
    internal_approved       = models.BooleanField(default=False)
    external_approved       = models.BooleanField(default=False)
    final_approved          = models.BooleanField(default=False)
    final_approved_at       = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name        = "Final Defense"
        verbose_name_plural = "Final Defenses"
        ordering            = ["-defense_date", "-defense_time"]

    def __str__(self):
        return (
            f"Final Defense: {self.thesis.title[:40]} "
            f"— {self.defense_date}"
        )

    @property
    def is_completed(self):
        return self.result != self.Result.PENDING

    @property
    def result_color(self):
        return {
            "pass":                  "success",
            "pass_with_corrections": "warning",
            "fail":                  "danger",
            "pending":               "secondary",
        }.get(self.result, "secondary")

    @property
    def both_approved(self):
        return self.internal_approved and self.external_approved

    def check_final_approval(self):
        """Auto mark as final approved when both examiners approve."""
        from django.utils import timezone
        if self.both_approved and not self.final_approved:
            self.final_approved    = True
            self.final_approved_at = timezone.now()
            self.save(update_fields=["final_approved", "final_approved_at"])
            # Auto publish thesis
            self.thesis.status     = "approved"
            self.thesis.approved_at = timezone.now()
            self.thesis.save(update_fields=["status", "approved_at"])
            return True
        return False


# ---------------------------------------------------------------------------
# Defense Correction Submission
# ---------------------------------------------------------------------------

class DefenseCorrection(models.Model):
    """
    Student uploads corrected thesis after final defense.
    Both internal and external examiners must approve.
    """
    final_defense   = models.OneToOneField(
        FinalDefense,
        on_delete=models.CASCADE,
        related_name="correction",
    )
    submitted_by    = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )
    file            = models.FileField(
        upload_to="defense_corrections/",
        max_length=500,
    )
    file_size       = models.PositiveIntegerField(default=0)
    change_summary  = models.TextField()
    submitted_at    = models.DateTimeField(auto_now_add=True)

    # Examiner approvals
    internal_approved       = models.BooleanField(default=False)
    internal_approved_at    = models.DateTimeField(null=True, blank=True)
    internal_notes          = models.TextField(blank=True)

    external_approved       = models.BooleanField(default=False)
    external_approved_at    = models.DateTimeField(null=True, blank=True)
    external_notes          = models.TextField(blank=True)

    class Meta:
        verbose_name = "Defense Correction"

    def __str__(self):
        return f"Correction for {self.final_defense.thesis.title[:40]}"

    @property
    def file_size_mb(self):
        return round(self.file_size / (1024 * 1024), 2)

    @property
    def both_approved(self):
        return self.internal_approved and self.external_approved
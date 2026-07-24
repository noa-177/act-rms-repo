"""
defense/models.py
Defense models with program-aware scoring.

Scoring formulas:
  BSC (CS + BA):
    Final = Advisor_total × (bsc_advisor_weight/100)
          + IER_total × (bsc_examiner_weight/100)
    External examiner optional.

  MSC (CS + BA):
    Final = IER_total × (msc_internal_weight/100)
          + EER_total × (msc_external_weight/100)
    External examiner MANDATORY.

Weights are stored in DepartmentSettings and set by the Department Head.
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _


class DefenseCriterion(models.Model):
    """
    A weighted evaluation criterion.
    Can be department-specific (department FK set) or global (null).
    Department Head can edit criteria for their department.
    """

    class AppliesTo(models.TextChoices):
        BSC  = "bsc",  "BSC Programs Only"
        MSC  = "msc",  "MSC Programs Only"
        ALL  = "all",  "All Programs"

    name        = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    weight      = models.FloatField(
        help_text="Percentage weight 0–100. All active criteria for a program should sum to 100."
    )
    applies_to  = models.CharField(max_length=10, choices=AppliesTo.choices, default=AppliesTo.ALL)
    department  = models.ForeignKey(
        "repository.Department",
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="defense_criteria",
        help_text="Null = applies to all departments",
    )
    is_active   = models.BooleanField(default=True)
    order       = models.PositiveSmallIntegerField(default=1)
    created_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering            = ["department", "order", "name"]
        verbose_name        = "Defense Criterion"
        verbose_name_plural = "Defense Criteria"

    def __str__(self):
        dept = f" [{self.department.code}]" if self.department else " [Global]"
        return f"{self.name} ({self.weight}%){dept}"

    @classmethod
    def for_defense(cls, defense_type: str, department=None):
        """
        Return active criteria for a defense type ('bsc' or 'msc') and department.
        Department-specific criteria take precedence over global ones.
        """
        from django.db.models import Q
        qs = cls.objects.filter(
            is_active=True,
            applies_to__in=[defense_type, "all"],
        ).filter(
            Q(department=department) | Q(department=None)
        ).order_by("order")
        # If dept-specific exist, use only those; otherwise fall back to global
        dept_qs = qs.filter(department=department)
        if dept_qs.exists():
            return dept_qs
        return qs.filter(department=None)

    @classmethod
    def total_weight(cls, defense_type: str, department=None) -> float:
        return sum(c.weight for c in cls.for_defense(defense_type, department))


class DefenseScore(models.Model):
    """
    One row per evaluator per criterion per defense.
    weighted_score = raw_score × (criterion.weight / 100)

    evaluator_type distinguishes:
      - 'advisor'             → BSC only, counts toward advisor contribution
      - 'internal_examiner'   → both BSC and MSC
      - 'external_examiner'   → MSC (mandatory), BSC (optional)
    """

    class EvaluatorType(models.TextChoices):
        ADVISOR            = "advisor",           "Advisor"
        INTERNAL_EXAMINER  = "internal_examiner", "Internal Examiner"
        EXTERNAL_EXAMINER  = "external_examiner", "External Examiner"

    proposal_defense = models.ForeignKey(
        "ProposalDefense", on_delete=models.CASCADE,
        null=True, blank=True, related_name="defense_scores",
    )
    final_defense = models.ForeignKey(
        "FinalDefense", on_delete=models.CASCADE,
        null=True, blank=True, related_name="defense_scores",
    )

    criterion       = models.ForeignKey(DefenseCriterion, on_delete=models.CASCADE, related_name="scores")
    examiner        = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    evaluator_type  = models.CharField(max_length=20, choices=EvaluatorType.choices, default=EvaluatorType.INTERNAL_EXAMINER)
    score           = models.FloatField(help_text="Raw score (0–100)")
    weighted_score  = models.FloatField(editable=False, default=0.0)
    notes           = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = "Defense Score"
        verbose_name_plural = "Defense Scores"

    def __str__(self):
        return f"{self.criterion.name}: {self.score} → {self.weighted_score:.1f} ({self.get_evaluator_type_display()})"

    def save(self, *args, **kwargs):
        self.weighted_score = round(self.score * (self.criterion.weight / 100), 2)
        super().save(*args, **kwargs)


class ProposalDefense(models.Model):
    """
    Phase 1 Defense OR Progress Defense.
    """

    class DefenseType(models.TextChoices):
        PHASE1    = "phase1_defense",   "Phase 1 Defense"
        PROGRESS  = "progress_defense", "Progress Defense"

    class Result(models.TextChoices):
        PASS                  = "pass",                  "Pass"
        PASS_WITH_CORRECTIONS = "pass_with_corrections", "Pass with Corrections"
        MAJOR_REVISION        = "major_revision",        "Major Revision Required"
        FAIL                  = "fail",                  "Fail"

    proposal         = models.ForeignKey(
        "proposals.Proposal", on_delete=models.CASCADE, related_name="defenses"
    )
    defense_type     = models.CharField(max_length=20, choices=DefenseType.choices, default=DefenseType.PHASE1)
    document_package = models.ForeignKey(
        "chapters.DocumentPackage", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="phase1_defenses",
    )

    defense_date  = models.DateField()
    defense_time  = models.TimeField()
    room          = models.CharField(max_length=100)
    venue_notes   = models.TextField(blank=True)

    internal_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="internal_proposal_defenses",
    )
    external_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="external_proposal_defenses",
    )
    chairperson = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="chaired_proposal_defenses",
    )

    result            = models.CharField(max_length=25, choices=Result.choices, blank=True)
    questions_asked   = models.TextField(blank=True)
    general_comments  = models.TextField(blank=True)

    # Progress Defense fields
    progress_comments          = models.TextField(blank=True)
    progress_is_satisfactory   = models.BooleanField(null=True, blank=True)

    scheduled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name="scheduled_proposal_defenses",
    )
    scheduled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering            = ["-defense_date", "-defense_time"]
        verbose_name        = "Proposal / Progress Defense"
        verbose_name_plural = "Proposal / Progress Defenses"

    def __str__(self):
        return f"{self.get_defense_type_display()} — {self.proposal.student.get_full_name()} — {self.defense_date}"

    @property
    def result_color(self):
        return {"pass": "success", "pass_with_corrections": "info", "major_revision": "warning", "fail": "danger"}.get(self.result, "secondary")

    @property
    def is_phase1(self):
        return self.defense_type == self.DefenseType.PHASE1

    @property
    def is_progress(self):
        return self.defense_type == self.DefenseType.PROGRESS

    def _get_dept_settings(self):
        from dept_admin.models import DepartmentSettings
        dept = self.proposal.department
        if dept:
            settings_obj, _ = DepartmentSettings.objects.get_or_create(department=dept)
            return settings_obj
        return None

    def _is_bsc(self):
        student = self.proposal.student
        return student.is_bsc if student else False

    @property
    def total_weighted_score(self):
        """Calculate final score considering program type and dept weights."""
        scores = self.defense_scores.all()
        if not scores.exists():
            return None

        dept_settings = self._get_dept_settings()
        if not dept_settings:
            return None

        if self._is_bsc():
            # BSC: Advisor × advisor_weight% + IER × examiner_weight%
            advisor_scores = scores.filter(evaluator_type="advisor")
            ier_scores     = scores.filter(evaluator_type="internal_examiner")

            advisor_total = sum(s.weighted_score for s in advisor_scores)
            ier_total     = sum(s.weighted_score for s in ier_scores)

            final = (
                advisor_total * (dept_settings.bsc_advisor_weight / 100) +
                ier_total     * (dept_settings.bsc_examiner_weight / 100)
            )
        else:
            # MSC: IER × internal_weight% + EER × external_weight%
            ier_scores = scores.filter(evaluator_type="internal_examiner")
            eer_scores = scores.filter(evaluator_type="external_examiner")

            ier_total = sum(s.weighted_score for s in ier_scores)
            eer_total = sum(s.weighted_score for s in eer_scores)

            final = (
                ier_total * (dept_settings.msc_internal_weight / 100) +
                eer_total * (dept_settings.msc_external_weight / 100)
            )

        return round(final, 1)

    @property
    def grade_label(self):
        score = self.total_weighted_score
        if score is None:
            return None
        dept_settings = self._get_dept_settings()
        if dept_settings:
            return dept_settings.get_grade_label(score)
        return None

    @property
    def has_been_scored(self):
        return self.defense_scores.exists()


class FinalDefense(models.Model):
    """
    Final Defense — requires approved Final DocumentPackage ≥ 7 days old.
    Passing auto-publishes the thesis.
    """

    class Result(models.TextChoices):
        PASS                  = "pass",                  "Pass"
        PASS_WITH_CORRECTIONS = "pass_with_corrections", "Pass with Minor Corrections"
        MAJOR_REVISION        = "major_revision",        "Major Revision Required"
        FAIL                  = "fail",                  "Fail"

    thesis           = models.ForeignKey("repository.Thesis", on_delete=models.CASCADE, related_name="final_defenses")
    document_package = models.ForeignKey(
        "chapters.DocumentPackage", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="final_defenses",
    )

    defense_date  = models.DateField()
    defense_time  = models.TimeField()
    room          = models.CharField(max_length=100)
    venue_notes   = models.TextField(blank=True)

    internal_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="internal_final_defenses",
    )
    external_examiner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="external_final_defenses",
    )
    chairperson = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="chaired_final_defenses",
    )

    result           = models.CharField(max_length=25, choices=Result.choices, blank=True)
    questions_asked  = models.TextField(blank=True)
    general_comments = models.TextField(blank=True)

    scheduled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name="scheduled_final_defenses",
    )
    scheduled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering            = ["-defense_date"]
        verbose_name        = "Final Defense"
        verbose_name_plural = "Final Defenses"

    def __str__(self):
        return f"Final Defense — {self.thesis.title[:40]} — {self.defense_date}"

    @property
    def result_color(self):
        return {"pass": "success", "pass_with_corrections": "info", "major_revision": "warning", "fail": "danger"}.get(self.result, "secondary")

    def _get_dept_settings(self):
        from dept_admin.models import DepartmentSettings
        dept = self.thesis.department
        if dept:
            settings_obj, _ = DepartmentSettings.objects.get_or_create(department=dept)
            return settings_obj
        return None

    def _is_bsc(self):
        student = self.thesis.uploaded_by
        return student.is_bsc if student else False

    @property
    def total_weighted_score(self):
        scores = self.defense_scores.all()
        if not scores.exists():
            return None

        dept_settings = self._get_dept_settings()
        if not dept_settings:
            return None

        if self._is_bsc():
            advisor_scores = scores.filter(evaluator_type="advisor")
            ier_scores     = scores.filter(evaluator_type="internal_examiner")
            advisor_total  = sum(s.weighted_score for s in advisor_scores)
            ier_total      = sum(s.weighted_score for s in ier_scores)
            final = (
                advisor_total * (dept_settings.bsc_advisor_weight / 100) +
                ier_total     * (dept_settings.bsc_examiner_weight / 100)
            )
        else:
            ier_scores = scores.filter(evaluator_type="internal_examiner")
            eer_scores = scores.filter(evaluator_type="external_examiner")
            ier_total  = sum(s.weighted_score for s in ier_scores)
            eer_total  = sum(s.weighted_score for s in eer_scores)
            final = (
                ier_total * (dept_settings.msc_internal_weight / 100) +
                eer_total * (dept_settings.msc_external_weight / 100)
            )

        return round(final, 1)

    @property
    def grade_label(self):
        score = self.total_weighted_score
        if score is None:
            return None
        dept_settings = self._get_dept_settings()
        if dept_settings:
            return dept_settings.get_grade_label(score)
        return None

    @property
    def has_been_scored(self):
        return self.defense_scores.exists()


class DefenseCorrection(models.Model):
    """Post-final-defense corrections — dual examiner approval auto-publishes thesis."""
    final_defense     = models.OneToOneField(FinalDefense, on_delete=models.CASCADE, related_name="correction")
    student_notes     = models.TextField()
    file              = models.FileField(upload_to="defense_corrections/", null=True, blank=True)
    submitted_at      = models.DateTimeField(auto_now_add=True)
    internal_approved = models.BooleanField(default=False)
    external_approved = models.BooleanField(default=False)
    internal_notes    = models.TextField(blank=True)
    external_notes    = models.TextField(blank=True)

    @property
    def both_approved(self):
        return self.internal_approved and self.external_approved

    def __str__(self):
        return f"Correction for {self.final_defense}"
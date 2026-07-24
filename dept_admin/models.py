"""
dept_admin/models.py
Department-specific customizable settings managed by the Department Head.

DepartmentSettings stores everything a dept head can change:
  - BSC scoring weights (advisor %, examiner %)
  - MSC scoring weights (IER %, EER %)
  - Whether external examiner is required for BSC
  - Custom contribution labels
"""

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator


class DepartmentSettings(models.Model):
    """
    One row per department. Created automatically when the dept is seeded.
    Department Head can edit all fields via the settings page.
    """

    department = models.OneToOneField(
        "repository.Department",
        on_delete=models.CASCADE,
        related_name="settings",
    )

    # ------------------------------------------------------------------
    # BSC scoring weights
    # ------------------------------------------------------------------
    bsc_advisor_weight = models.FloatField(
        default=40.0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Percentage of final BSC score contributed by the advisor (default: 40%)",
    )
    bsc_examiner_weight = models.FloatField(
        default=60.0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Percentage contributed by the internal examiner for BSC (default: 60%)",
    )
    bsc_external_required = models.BooleanField(
        default=False,
        help_text="Whether an external examiner is mandatory for BSC defenses",
    )

    # ------------------------------------------------------------------
    # MSC scoring weights
    # ------------------------------------------------------------------
    msc_internal_weight = models.FloatField(
        default=40.0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Percentage contributed by the internal examiner for MSC (default: 40%)",
    )
    msc_external_weight = models.FloatField(
        default=60.0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Percentage contributed by the external examiner for MSC (default: 60%)",
    )
    msc_external_required = models.BooleanField(
        default=True,
        help_text="Whether an external examiner is mandatory for MSC (always True by policy)",
    )

    # ------------------------------------------------------------------
    # Grading scale (used for result labels)
    # ------------------------------------------------------------------
    grade_excellent_min  = models.FloatField(default=85.0, help_text="Minimum score for Excellent")
    grade_very_good_min  = models.FloatField(default=75.0, help_text="Minimum score for Very Good")
    grade_good_min       = models.FloatField(default=60.0, help_text="Minimum score for Good")
    grade_satisfactory_min = models.FloatField(default=50.0, help_text="Minimum score for Satisfactory")
    # Anything below satisfactory_min = Fail

    updated_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="settings_updates",
    )
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name        = "Department Settings"
        verbose_name_plural = "Department Settings"

    def __str__(self):
        return f"Settings — {self.department.name}"

    @property
    def bsc_weights_valid(self):
        return abs((self.bsc_advisor_weight + self.bsc_examiner_weight) - 100.0) < 0.01

    @property
    def msc_weights_valid(self):
        return abs((self.msc_internal_weight + self.msc_external_weight) - 100.0) < 0.01

    def get_grade_label(self, score: float) -> str:
        if score >= self.grade_excellent_min:
            return "Excellent"
        if score >= self.grade_very_good_min:
            return "Very Good"
        if score >= self.grade_good_min:
            return "Good"
        if score >= self.grade_satisfactory_min:
            return "Satisfactory"
        return "Fail"

    def get_grade_color(self, score: float) -> str:
        label = self.get_grade_label(score)
        return {
            "Excellent":    "success",
            "Very Good":    "primary",
            "Good":         "info",
            "Satisfactory": "warning",
            "Fail":         "danger",
        }.get(label, "secondary")
"""
chapters/models.py
Two-phase academic documentation workflow.

Phase 1 (Semester 1):
  Student submits Chapters 1–4 together → Advisor reviews → Package approved
  → Admin schedules Phase 1 Defense (gate: approved Phase 1 package)

Phase 2 (Semester 2):
  Mid-semester: Advisor approves student for Progress Defense
  → Admin schedules Progress Defense (examiners give comments only)
  End: Student submits Chapters 5–6 → Final Package → Advisor approves
  → Admin schedules Final Defense (gate: package approved ≥ 7 days ago)
  → If PASSED → thesis auto-published

Chapter requirements are dynamic and can be adjusted by department head or admin.
"""

import os
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from datetime import timedelta


def chapter_upload_path(instance, filename):
    import uuid
    ext = os.path.splitext(filename)[1].lower()
    return os.path.join(
        "chapter_files",
        f"proposal_{instance.package.proposal_id}",
        f"ch{instance.chapter_template.chapter_number}_{uuid.uuid4().hex[:8]}{ext}",
    )


class ChapterTemplate(models.Model):
    """
    Defines what chapters are required for a given phase.
    department=None means it applies to ALL departments.
    Department head can edit title/description/is_required/order.
    Admin can create new custom chapters.
    """

    class Phase(models.IntegerChoices):
        PHASE_1 = 1, "Phase 1 — First Semester"
        PHASE_2 = 2, "Phase 2 — Second Semester"

    department = models.ForeignKey(
        "repository.Department",
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name="chapter_templates",
        help_text="Leave blank to apply to all departments",
    )
    phase          = models.IntegerField(choices=Phase.choices)
    chapter_number = models.PositiveSmallIntegerField()
    title          = models.CharField(max_length=200)
    description    = models.TextField(
        blank=True,
        help_text="What students should include in this chapter",
    )
    is_required    = models.BooleanField(default=True)
    order          = models.PositiveSmallIntegerField(default=1)
    created_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True,
    )
    created_at     = models.DateTimeField(auto_now_add=True)
    updated_at     = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["phase", "order", "chapter_number"]
        verbose_name = "Chapter Template"
        verbose_name_plural = "Chapter Templates"

    def __str__(self):
        dept = f" ({self.department.code})" if self.department else " (All Departments)"
        return f"Phase {self.phase} — Ch.{self.chapter_number}: {self.title}{dept}"

    @classmethod
    def get_for_proposal(cls, proposal, phase):
        """
        Return the chapter templates for a proposal's department and phase.
        Prefers department-specific templates; falls back to universal ones.
        """
        dept_qs = cls.objects.filter(
            department=proposal.department, phase=phase
        ).order_by("order")
        if dept_qs.exists():
            return dept_qs
        return cls.objects.filter(
            department=None, phase=phase
        ).order_by("order")


class DocumentPackage(models.Model):
    """
    A student's complete document submission for a given phase.
    All required chapters are uploaded at once and reviewed by the advisor.
    """

    class PackageType(models.TextChoices):
        PHASE1 = "phase1", "Phase 1 Package (Chapters 1–4)"
        FINAL  = "final",  "Final Package (All Chapters)"

    class Status(models.TextChoices):
        DRAFT             = "draft",             "Draft"
        SUBMITTED         = "submitted",          "Submitted to Advisor"
        REVISION_REQUIRED = "revision_required",  "Revision Required"
        ADVISOR_APPROVED  = "advisor_approved",    "Advisor Approved"
        DEFENSE_READY     = "defense_ready",       "Ready for Defense"

    student       = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="document_packages",
    )
    proposal      = models.ForeignKey(
        "proposals.Proposal", on_delete=models.CASCADE,
        related_name="document_packages",
    )
    package_type  = models.CharField(max_length=10, choices=PackageType.choices)
    status        = models.CharField(
        max_length=25, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    version       = models.PositiveSmallIntegerField(default=1)
    student_notes = models.TextField(blank=True)
    advisor_notes = models.TextField(blank=True)

    submitted_at        = models.DateTimeField(null=True, blank=True)
    advisor_approved_at = models.DateTimeField(null=True, blank=True)
    advisor_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="approved_packages",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Document Package"
        verbose_name_plural = "Document Packages"

    def __str__(self):
        return (
            f"{self.get_package_type_display()} — "
            f"{self.student.get_full_name()} v{self.version}"
        )

    # ------------------------------------------------------------------
    # Business logic helpers
    # ------------------------------------------------------------------

    @property
    def earliest_defense_date(self):
        """Final Defense gate: cannot be scheduled until 7 days after approval."""
        if self.advisor_approved_at:
            return (self.advisor_approved_at + timedelta(days=7)).date()
        return None

    @property
    def days_until_defense_eligible(self):
        if not self.earliest_defense_date:
            return None
        delta = self.earliest_defense_date - timezone.now().date()
        return max(0, delta.days)

    @property
    def is_phase1_defense_ready(self):
        return self.status in [
            self.Status.ADVISOR_APPROVED,
            self.Status.DEFENSE_READY,
        ]

    @property
    def is_final_defense_ready(self):
        if self.package_type != self.PackageType.FINAL:
            return False
        if self.status not in [self.Status.ADVISOR_APPROVED, self.Status.DEFENSE_READY]:
            return False
        if not self.advisor_approved_at:
            return False
        return timezone.now().date() >= self.earliest_defense_date

    @property
    def status_color(self):
        return {
            "draft":             "secondary",
            "submitted":         "info",
            "revision_required": "warning",
            "advisor_approved":  "success",
            "defense_ready":     "primary",
        }.get(self.status, "secondary")

    @property
    def all_chapters_provided(self):
        return self.chapter_files.exists()


class ChapterFile(models.Model):
    """
    One file per chapter template within a DocumentPackage.
    Advisor can leave per-chapter notes and mark approval individually.
    """

    package          = models.ForeignKey(
        DocumentPackage, on_delete=models.CASCADE, related_name="chapter_files"
    )
    chapter_template = models.ForeignKey(ChapterTemplate, on_delete=models.CASCADE)
    file             = models.FileField(upload_to=chapter_upload_path, max_length=500)
    advisor_notes    = models.TextField(
        blank=True, help_text="Specific feedback for this chapter"
    )
    is_approved      = models.BooleanField(
        null=True, blank=True,
        help_text="None=pending, True=OK, False=needs revision",
    )
    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [["package", "chapter_template"]]
        ordering = ["chapter_template__order"]
        verbose_name = "Chapter File"
        verbose_name_plural = "Chapter Files"

    def __str__(self):
        return f"{self.chapter_template.title} — {self.package}"

    @property
    def approval_color(self):
        if self.is_approved is None:
            return "secondary"
        return "success" if self.is_approved else "warning"

    @property
    def approval_label(self):
        if self.is_approved is None:
            return "Pending Review"
        return "Approved" if self.is_approved else "Needs Revision"

    @property
    def filename(self):
        return os.path.basename(self.file.name) if self.file else "—"


class ProgressDefenseApproval(models.Model):
    """
    Advisor marks a student as ready for their Progress Defense.
    Admin can only schedule a Progress Defense after this record exists.
    """

    proposal    = models.OneToOneField(
        "proposals.Proposal", on_delete=models.CASCADE,
        related_name="progress_defense_approval",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="progress_approvals_given",
    )
    approved_at = models.DateTimeField(auto_now_add=True)
    notes       = models.TextField(blank=True)

    class Meta:
        verbose_name = "Progress Defense Approval"

    def __str__(self):
        return f"Progress approval for {self.proposal.student.get_full_name()}"
"""
topics/models.py
Pre-proposal Research Topic Approval gate.

Student submits Title + Abstract + Keywords -> Department reviews
(Department.head, or Admin) -> Approved/Rejected. Only an APPROVED
topic unlocks full proposal submission.
"""

from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.urls import reverse


class ResearchTopic(models.Model):

    class Status(models.TextChoices):
        PENDING  = "pending",  _("Pending Review")
        APPROVED = "approved", _("Approved")
        REJECTED = "rejected", _("Rejected")

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="research_topics",
        limit_choices_to={"role": "student"},
    )
    title         = models.CharField(max_length=500)
    abstract      = models.TextField()
    research_area = models.CharField(max_length=200, blank=True)
    keywords      = models.CharField(
        max_length=500, blank=True,
        help_text="Comma-separated keywords"
    )
    department    = models.ForeignKey(
        "repository.Department",
        on_delete=models.SET_NULL,
        null=True,
    )

    status        = models.CharField(
        max_length=15, choices=Status.choices,
        default=Status.PENDING, db_index=True
    )

    reviewed_by   = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="reviewed_topics",
    )
    review_notes  = models.TextField(blank=True)

    submitted_at  = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)
    reviewed_at   = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering            = ["-submitted_at"]
        verbose_name        = "Research Topic"
        verbose_name_plural = "Research Topics"
        indexes             = [
            models.Index(fields=["status", "department"]),
            models.Index(fields=["student"]),
        ]

    def __str__(self):
        return f"{self.title} — {self.student.get_full_name()}"

    def get_absolute_url(self):
        return reverse("topics:detail", kwargs={"pk": self.pk})

    @property
    def keyword_list(self):
        return [k.strip() for k in self.keywords.split(",") if k.strip()]

    @property
    def has_proposal(self):
        return self.proposals.exists()

    @property
    def status_color(self):
        return {
            "pending":  "warning",
            "approved": "success",
            "rejected": "danger",
        }.get(self.status, "secondary")

    def can_review(self, user):
        """Department head OR admin may review this topic."""
        if user.is_admin_role or user.is_superuser:
            return True
        if self.department and self.department.head_id == user.id:
            return True
        return False
"""
Extended User model with new roles, email verification,
and full audit trail.
"""

import secrets
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from .validators import validate_student_id


class User(AbstractUser):

    class Role(models.TextChoices):
        ADMIN               = "admin",              _("Administrator")
        ADVISOR             = "advisor",            _("Advisor")
        INTERNAL_EXAMINER   = "internal_examiner",  _("Internal Examiner")
        EXTERNAL_EXAMINER   = "external_examiner",  _("External Examiner")
        STUDENT             = "student",            _("Student")
        COORDINATOR = "COORDINATOR", "Coordinator"
        
        
    # ------------------------------------------------------------
    # BACKWARD COMPATIBILITY PROPERTIES (FIX YOUR ERROR)
    # ------------------------------------------------------------

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_advisor(self):
        return self.role == self.Role.ADVISOR

    @property
    def is_coordinator(self):
        return self.role == self.Role.COORDINATOR

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    # Core
    role        = models.CharField(
        max_length=25, choices=Role.choices,
        default=Role.STUDENT, db_index=True
    )
    email       = models.EmailField(_("email address"), unique=True)
    avatar = models.ImageField(
        upload_to="avatars/",
        null=True,
        blank=True,
        help_text="Upload JPG, PNG or GIF — max 5MB"
    )
    bio         = models.TextField(blank=True)
    phone       = models.CharField(max_length=20, blank=True)
    student_id = models.CharField(
        max_length=30,
        blank=True,
        null=True,
        unique=True,
        validators=[validate_student_id],
        help_text="Format: NNN/PROGRAM-BX/YYYY e.g. 001/BSC-B1/2022"
    )

    # Department (FK to repository)
    department  = models.ForeignKey(
        "repository.Department",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="members",
    )

    # Account status
    is_approved         = models.BooleanField(default=False)
    is_email_verified   = models.BooleanField(default=False)
    last_seen           = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD  = "email"
    REQUIRED_FIELDS = ["username", "first_name", "last_name"]

    class Meta:
        verbose_name        = "User"
        verbose_name_plural = "Users"
        ordering            = ["-date_joined"]
        indexes             = [
            models.Index(fields=["role"]),
            models.Index(fields=["email"]),
        ]

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_role_display()})"

    # ------------------------------------------------------------------
    # Role helpers
    # ------------------------------------------------------------------
    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def is_advisor(self):
        return self.role == self.Role.ADVISOR

    @property
    def is_internal_examiner(self):
        return self.role == self.Role.INTERNAL_EXAMINER

    @property
    def is_external_examiner(self):
        return self.role == self.Role.EXTERNAL_EXAMINER

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_examiner(self):
        return self.role in [
            self.Role.INTERNAL_EXAMINER,
            self.Role.EXTERNAL_EXAMINER,
        ]

    @property
    def can_approve(self):
        return self.role in [
            self.Role.ADMIN,
            self.Role.INTERNAL_EXAMINER,
            self.Role.EXTERNAL_EXAMINER,
        ]

    @property
    def can_upload(self):
        return self.role in [
            self.Role.ADMIN,
            self.Role.ADVISOR,
            self.Role.STUDENT,
        ]

    def get_avatar_url(self):
        if self.avatar:
            return self.avatar.url
        return "/static/images/default_avatar.png"


# ---------------------------------------------------------------------------
# Email Verification Token
# ---------------------------------------------------------------------------

class EmailVerificationToken(models.Model):
    """
    One-time token sent to user email after registration.
    User must click the link before the account is activated.
    """
    user        = models.OneToOneField(
        User, on_delete=models.CASCADE,
        related_name="email_verification"
    )
    token       = models.CharField(max_length=64, unique=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    is_used     = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Email Verification Token"

    def __str__(self):
        return f"Verification for {self.user.email}"

    def is_valid(self):
        from datetime import timedelta
        from django.conf import settings
        hours = getattr(settings, "EMAIL_VERIFICATION_EXPIRY_HOURS", 24)
        return (
            not self.is_used
            and (timezone.now() - self.created_at) < timedelta(hours=hours)
        )

    @classmethod
    def generate_for(cls, user):
        """Create or replace a verification token for a user."""
        cls.objects.filter(user=user).delete()
        token = secrets.token_urlsafe(32)
        return cls.objects.create(user=user, token=token)


# ---------------------------------------------------------------------------
# Password Reset Token
# ---------------------------------------------------------------------------

class PasswordResetOTP(models.Model):
    user        = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name="reset_otps"
    )
    token       = models.CharField(max_length=64, unique=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    is_used     = models.BooleanField(default=False)

    def is_valid(self):
        from datetime import timedelta
        return (
            not self.is_used
            and (timezone.now() - self.created_at) < timedelta(hours=1)
        )

    def __str__(self):
        return f"OTP for {self.user.email}"


# ---------------------------------------------------------------------------
# Activity Log
# ---------------------------------------------------------------------------

class ActivityLog(models.Model):

    class ActionType(models.TextChoices):
        LOGIN               = "login",              _("Login")
        LOGOUT              = "logout",             _("Logout")
        REGISTER            = "register",           _("Registered")
        EMAIL_VERIFIED      = "email_verified",     _("Email Verified")
        VIEW_THESIS         = "view_thesis",        _("Viewed Thesis")
        UPLOAD              = "upload",             _("Uploaded Document")
        SEARCH              = "search",             _("Search")
        PROFILE_UPDATE      = "profile_update",     _("Profile Updated")
        APPROVAL            = "approval",           _("Approved")
        REJECTION           = "rejection",          _("Rejected")
        PLAGIARISM_CHECK    = "plagiarism_check",   _("Plagiarism Check")
        PROPOSAL_SUBMIT     = "proposal_submit",    _("Proposal Submitted")
        PROPOSAL_REVIEW     = "proposal_review",    _("Proposal Reviewed")
        DEFENSE_SCHEDULED   = "defense_scheduled",  _("Defense Scheduled")
        DEFENSE_COMPLETED   = "defense_completed",  _("Defense Completed")
        MILESTONE_UPDATE    = "milestone_update",   _("Milestone Updated")

    user        = models.ForeignKey(
        User, on_delete=models.SET_NULL,
        null=True, related_name="activity_logs"
    )
    action      = models.CharField(max_length=30, choices=ActionType.choices)
    ip_address  = models.GenericIPAddressField(null=True, blank=True)
    user_agent  = models.TextField(blank=True)
    object_id   = models.PositiveIntegerField(null=True, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    extra_data  = models.JSONField(default=dict, blank=True)
    timestamp   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]
        indexes  = [
            models.Index(fields=["-timestamp"]),
            models.Index(fields=["user", "-timestamp"]),
            models.Index(fields=["action"]),
        ]

    def __str__(self):
        return f"{self.user} — {self.get_action_display()} at {self.timestamp:%Y-%m-%d %H:%M}"
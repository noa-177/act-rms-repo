"""
accounts/models.py
Custom user model with ACT roles including Dean and Department Head.
"""

import os
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from .validators import validate_student_id, get_program_type_from_id, get_department_code_from_id


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.ADMIN)
        extra_fields.setdefault("is_approved", True)
        extra_fields.setdefault("is_email_verified", True)
        return self.create_user(email, password, **extra_fields)


def avatar_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"avatars/user_{instance.pk}{ext}"


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        ADMIN              = "admin",              _("System Administrator")
        DEAN               = "dean",               _("Dean")
        DEPT_HEAD          = "dept_head",           _("Department Head")
        ADVISOR            = "advisor",             _("Advisor")
        INTERNAL_EXAMINER  = "internal_examiner",   _("Internal Examiner")
        EXTERNAL_EXAMINER  = "external_examiner",   _("External Examiner")
        STUDENT            = "student",             _("Student")

    email      = models.EmailField(unique=True)
    username   = models.CharField(max_length=50, unique=True)
    first_name = models.CharField(max_length=100, blank=True)
    last_name  = models.CharField(max_length=100, blank=True)
    role       = models.CharField(max_length=25, choices=Role.choices, default=Role.STUDENT, db_index=True)
    department = models.ForeignKey(
        "repository.Department",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="members",
    )
    # Student-only fields
    student_id = models.CharField(
        max_length=30, blank=True, null=True, unique=True,
        validators=[validate_student_id],
        help_text="Format: NNN/PROGRAM-BX/YYYY e.g. 001/BSC-CS-B1/2022",
    )
    phone  = models.CharField(max_length=30, blank=True)
    bio    = models.TextField(blank=True)
    avatar = models.ImageField(upload_to=avatar_upload_path, null=True, blank=True)

    is_active         = models.BooleanField(default=True)
    is_staff          = models.BooleanField(default=False)
    is_approved       = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)

    date_joined = models.DateTimeField(default=timezone.now)
    last_seen   = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD  = "email"
    REQUIRED_FIELDS = ["username"]

    objects = UserManager()

    class Meta:
        verbose_name        = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_role_display()})"

    def get_full_name(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.username

    def get_avatar_url(self):
        if self.avatar:
            return self.avatar.url
        name = (self.first_name or self.username)[0].upper()
        return f"https://ui-avatars.com/api/?name={name}&background=4F6D7A&color=fff&size=128"

    # ------------------------------------------------------------------
    # Role convenience properties
    # ------------------------------------------------------------------

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def is_dean(self):
        return self.role == self.Role.DEAN

    @property
    def is_dept_head(self):
        return self.role == self.Role.DEPT_HEAD

    @property
    def is_advisor(self):
        return self.role == self.Role.ADVISOR

    @property
    def is_examiner(self):
        return self.role in [self.Role.INTERNAL_EXAMINER, self.Role.EXTERNAL_EXAMINER]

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
    def can_upload(self):
        """Students and admins can upload thesis files."""
        return self.role in [self.Role.ADMIN, self.Role.STUDENT]

    @property
    def can_approve(self):
        """Roles that can approve / manage system-wide."""
        return self.role in [
            self.Role.ADMIN, self.Role.DEAN, self.Role.DEPT_HEAD,
        ]

    # ------------------------------------------------------------------
    # Program / department convenience
    # ------------------------------------------------------------------

    @property
    def program_type(self):
        """Derive program type from student ID. Only meaningful for students."""
        return get_program_type_from_id(self.student_id)

    @property
    def is_bsc(self):
        return self.program_type in ("bsc_cs", "bsc_ba")

    @property
    def is_msc(self):
        return self.program_type in ("msc_cs", "msc_ba")

    @property
    def program_label(self):
        labels = {
            "bsc_cs": "BSC Computer Science",
            "bsc_ba": "BSC Business Administration",
            "msc_cs": "MSC Computer Science",
            "msc_ba": "MSC Business Administration",
        }
        return labels.get(self.program_type, "")

    def department_from_student_id(self):
        """Return 'CS' or 'BA' department code from student ID."""
        return get_department_code_from_id(self.student_id)


class EmailVerificationToken(models.Model):
    user       = models.OneToOneField(User, on_delete=models.CASCADE, related_name="verification_token")
    token      = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        from django.conf import settings
        hours = getattr(settings, "EMAIL_VERIFICATION_EXPIRY_HOURS", 24)
        return timezone.now() > self.created_at + timezone.timedelta(hours=hours)

    def __str__(self):
        return f"Token for {self.user.email}"


class PasswordResetOTP(models.Model):
    user       = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_resets")
    token      = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    used       = models.BooleanField(default=False)

    def is_expired(self):
        return timezone.now() > self.created_at + timezone.timedelta(hours=1)


class ActivityLog(models.Model):
    class ActionType(models.TextChoices):
        LOGIN            = "login",            "Login"
        LOGOUT           = "logout",           "Logout"
        REGISTER         = "register",         "Register"
        UPLOAD           = "upload",           "Thesis Upload"
        APPROVE          = "approve",          "Approval"
        REJECT           = "reject",           "Rejection"
        PROPOSAL_SUBMIT  = "proposal_submit",  "Proposal Submitted"
        PROPOSAL_REVIEW  = "proposal_review",  "Proposal Reviewed"
        PLAGIARISM_CHECK = "plagiarism_check", "Plagiarism Check"
        PASSWORD_RESET   = "password_reset",   "Password Reset"
        PROFILE_UPDATE   = "profile_update",   "Profile Update"

    user       = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="activity_logs")
    action     = models.CharField(max_length=30, choices=ActionType.choices)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    object_id  = models.PositiveIntegerField(null=True, blank=True)
    object_repr = models.CharField(max_length=200, blank=True)
    timestamp  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Activity Log"

    def __str__(self):
        return f"{self.user} — {self.action} @ {self.timestamp:%Y-%m-%d %H:%M}"

    def get_action_display_icon(self):
        icons = {
            "login": "bi-box-arrow-in-right",
            "logout": "bi-box-arrow-left",
            "upload": "bi-cloud-upload",
            "approve": "bi-check-circle",
            "reject": "bi-x-circle",
            "proposal_submit": "bi-file-earmark-text",
            "plagiarism_check": "bi-shield-check",
        }
        return icons.get(self.action, "bi-activity")
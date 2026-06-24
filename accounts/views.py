"""
accounts/views.py
Fixed: email verification flow, login blocking, register feedback.
"""

import secrets
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone

from .models import User, ActivityLog, PasswordResetOTP, EmailVerificationToken
from .forms import LoginForm, RegistrationForm, ProfileUpdateForm, PasswordChangeForm
from .decorators import role_required

from django.http import JsonResponse
from django.views.decorators.http import require_GET
import re


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = LoginForm(request, data=request.POST or None)

    if request.method == "POST" and form.is_valid():
        email    = form.cleaned_data.get("username")
        password = form.cleaned_data.get("password")
        remember = form.cleaned_data.get("remember_me")

        user = authenticate(request, username=email, password=password)

        if user:
            # Check email verification
            if not user.is_email_verified and not user.is_superuser:
                messages.warning(
                    request,
                    "Your email address has not been verified yet. "
                    "Please check your email for the verification link."
                )
                return render(request, "accounts/login.html", {"form": form})

            # Check admin approval
            if not user.is_approved and not user.is_superuser:
                messages.error(
                    request,
                    "Your account is pending administrator approval. "
                    "You will receive an email once approved."
                )
                return render(request, "accounts/login.html", {"form": form})

            # Check active
            if not user.is_active:
                messages.error(request, "This account has been deactivated.")
                return render(request, "accounts/login.html", {"form": form})

            login(request, user)
            if not remember:
                request.session.set_expiry(0)

            _log(user, ActivityLog.ActionType.LOGIN, request)
            user.last_seen = timezone.now()
            user.save(update_fields=["last_seen"])

            messages.success(request, f"Welcome back, {user.first_name}!")
            return redirect(request.GET.get("next", "dashboard:home"))

        else:
            messages.error(request, "Invalid email or password. Please try again.")

    return render(request, "accounts/login.html", {"form": form})


def logout_view(request):
    if request.user.is_authenticated:
        _log(request.user, ActivityLog.ActionType.LOGOUT, request)
    logout(request)
    messages.info(request, "You have been signed out successfully.")
    return redirect("accounts:login")


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = RegistrationForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        user = form.save()

        # Generate email verification token
        token_obj  = EmailVerificationToken.generate_for(user)
        verify_url = request.build_absolute_uri(
            f"/accounts/verify-email/{token_obj.token}/"
        )

        # Send verification email
        send_mail(
            subject="Verify Your Email — ACT Research System",
            message=(
                f"Dear {user.first_name},\n\n"
                f"Thank you for registering.\n\n"
                f"Please verify your email by clicking:\n{verify_url}\n\n"
                f"This link expires in 24 hours."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )

        _log(user, ActivityLog.ActionType.REGISTER, request)

        # In DEBUG mode show the link directly on screen
        # so developers don't need to dig through the terminal
        if settings.DEBUG:
            messages.info(
                request,
                f"DEBUG MODE — Click this link to verify your email: "
                f"<a href='{verify_url}' class='alert-link'>{verify_url}</a>"
            )

        # Redirect to a dedicated page — NOT login
        return redirect("accounts:registration_pending")

    return render(request, "accounts/register.html", {"form": form})


def registration_pending_view(request):
    """
    Shown after registration.
    Tells user to check their email.
    """
    return render(request, "accounts/registration_pending.html")


# ---------------------------------------------------------------------------
# Email Verification
# ---------------------------------------------------------------------------

def verify_email_view(request, token):
    token_obj = get_object_or_404(EmailVerificationToken, token=token)

    if not token_obj.is_valid():
        messages.error(
            request,
            "This verification link has expired or already been used."
        )
        return redirect("accounts:resend_verification")

    user                    = token_obj.user
    user.is_email_verified  = True
    user.is_approved        = True
    user.is_active          = True
    user.save(update_fields=["is_email_verified", "is_approved", "is_active"])

    token_obj.is_used = True
    token_obj.save()

    _log(user, ActivityLog.ActionType.EMAIL_VERIFIED, request)

    # Notify user
    try:
        from notifications.utils import notify
        notify(
            recipient           = user,
            notification_type   = "account_activated",
            title               = "Account Activated",
            message             = (
                "Your email has been verified and your account is now active. "
                "You can log in now."
            ),
        )
    except Exception:
        pass

    messages.success(
        request,
        f"Email verified successfully, {user.first_name}! "
        "Your account is now active. Please sign in."
    )
    return redirect("accounts:login")


def resend_verification_view(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        try:
            user = User.objects.get(email=email)
            if user.is_email_verified:
                messages.info(request, "Your email is already verified. You can log in.")
                return redirect("accounts:login")

            token_obj  = EmailVerificationToken.generate_for(user)
            verify_url = request.build_absolute_uri(
                f"/accounts/verify-email/{token_obj.token}/"
            )
            send_mail(
                subject="Verify Your Email — ACT Research System",
                message=(
                    f"Dear {user.first_name},\n\n"
                    f"Click to verify:\n{verify_url}\n\n"
                    f"Expires in 24 hours."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=True,
            )

            if settings.DEBUG:
                messages.info(
                    request,
                    f"DEBUG MODE — Verification link: "
                    f"<a href='{verify_url}' class='alert-link'>{verify_url}</a>"
                )

        except User.DoesNotExist:
            pass

        messages.success(
            request,
            "Verification email sent! Please check your inbox."
        )
        return redirect("accounts:login")

    return render(request, "accounts/resend_verification.html")


# ---------------------------------------------------------------------------
# Password Reset
# ---------------------------------------------------------------------------

def forgot_password_view(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        try:
            user      = User.objects.get(email=email)
            token     = secrets.token_urlsafe(32)
            PasswordResetOTP.objects.create(user=user, token=token)
            reset_url = request.build_absolute_uri(
                f"/accounts/reset-password/{token}/"
            )
            send_mail(
                subject="Password Reset — ACT Research System",
                message=(
                    f"Dear {user.first_name},\n\n"
                    f"Reset your password:\n{reset_url}\n\n"
                    f"Expires in 1 hour."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=True,
            )
            if settings.DEBUG:
                messages.info(
                    request,
                    f"DEBUG MODE — Reset link: "
                    f"<a href='{reset_url}' class='alert-link'>{reset_url}</a>"
                )
        except User.DoesNotExist:
            pass

        messages.info(
            request,
            "If that email is registered, a reset link has been sent."
        )
        return redirect("accounts:login")

    return render(request, "accounts/forgot_password.html")


def reset_password_view(request, token):
    otp = get_object_or_404(PasswordResetOTP, token=token)
    if not otp.is_valid():
        messages.error(request, "This reset link has expired or already been used.")
        return redirect("accounts:forgot_password")

    if request.method == "POST":
        p1 = request.POST.get("password1", "")
        p2 = request.POST.get("password2", "")
        if p1 != p2:
            messages.error(request, "Passwords do not match.")
        elif len(p1) < 8:
            messages.error(request, "Password must be at least 8 characters.")
        else:
            otp.user.set_password(p1)
            otp.user.save()
            otp.is_used = True
            otp.save()
            messages.success(
                request,
                "Password reset successfully! You can now log in."
            )
            return redirect("accounts:login")

    return render(request, "accounts/reset_password.html", {"token": token})


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

@login_required
def profile_view(request):
    user    = request.user
    form    = ProfileUpdateForm(
        request.POST or None,
        request.FILES or None,
        instance=user
    )
    pw_form = PasswordChangeForm(user, request.POST or None)

    if request.method == "POST":
        if "update_profile" in request.POST and form.is_valid():
            form.save()
            _log(user, ActivityLog.ActionType.PROFILE_UPDATE, request)
            messages.success(request, "Profile updated successfully.")
            return redirect("accounts:profile")

        if "change_password" in request.POST and pw_form.is_valid():
            user.set_password(pw_form.cleaned_data["new_password"])
            user.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Password changed successfully.")
            return redirect("accounts:profile")

    return render(request, "accounts/profile.html", {
        "form":            form,
        "pw_form":         pw_form,
        "thesis_count":    user.uploaded_thesis.count(),
        "recent_activity": user.activity_logs.order_by("-timestamp")[:10],
    })


# ---------------------------------------------------------------------------
# Admin — User Management
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def user_list_view(request):
    users       = User.objects.select_related("department").all()
    role_filter = request.GET.get("role")
    if role_filter:
        users = users.filter(role=role_filter)
    return render(request, "accounts/user_list.html", {
        "users":       users,
        "roles":       User.Role.choices,
        "active_role": role_filter,
    })


@login_required
@role_required("admin")
def approve_user_view(request, pk):
    user = get_object_or_404(User, pk=pk)

    # Approve AND verify email so they can log in
    user.is_approved       = True
    user.is_email_verified = True   # ← KEY FIX
    user.is_active         = True
    user.save()

    send_mail(
        subject="Account Approved — ACT Research System",
        message=(
            f"Dear {user.first_name},\n\n"
            f"Your account has been approved. You can now log in.\n\n"
            f"Email: {user.email}\n"
            f"Role: {user.get_role_display()}"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=True,
    )

    try:
        from notifications.utils import notify
        notify(
            recipient         = user,
            notification_type = "account_approved",
            title             = "Account Approved",
            message           = (
                "Your account has been approved by an administrator. "
                "You can now log in and access all features."
            ),
        )
    except Exception:
        pass

    messages.success(
        request,
        f"{user.get_full_name()} has been approved and can now log in."
    )
    return redirect("accounts:user_list")


@login_required
@role_required("admin")
def toggle_user_status(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user:
        messages.error(request, "You cannot deactivate your own account.")
    else:
        user.is_active = not user.is_active
        user.save()
        status = "activated" if user.is_active else "deactivated"
        messages.success(
            request,
            f"User {user.get_full_name()} has been {status}."
        )
    return redirect("accounts:user_list")


# ---------------------------------------------------------------------------
# Error Pages
# ---------------------------------------------------------------------------

def error_403(request, exception=None):
    return render(request, "errors/403.html", status=403)

def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)

def error_500(request):
    return render(request, "errors/500.html", status=500)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log(user, action, request, **kwargs):
    ip = (
        request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        or request.META.get("REMOTE_ADDR")
    )
    ActivityLog.objects.create(
        user       = user,
        action     = action,
        ip_address = ip,
        user_agent = request.META.get("HTTP_USER_AGENT", ""),
        **kwargs
    )

@require_GET
def check_username_availability(request):
    """
    AJAX endpoint: check if a username is taken.
    GET /accounts/check-username/?username=john.smith
    """
    username = request.GET.get("username", "").strip().lower()
    if not username:
        return JsonResponse({"available": False, "reason": "Empty username"})

    exists = User.objects.filter(username__iexact=username).exists()
    return JsonResponse({"available": not exists, "username": username})


@require_GET
def suggest_usernames(request):
    """
    AJAX endpoint: suggest usernames from a full name.
    GET /accounts/suggest-username/?full_name=John+Smith
    """
    full_name = request.GET.get("full_name", "").strip()
    if not full_name:
        return JsonResponse({"suggestions": []})

    # Clean and split name
    parts = re.sub(r"[^a-zA-Z\s]", "", full_name).strip().split()
    if len(parts) < 2:
        base = parts[0].lower() if parts else "user"
    else:
        base = f"{parts[0]}.{parts[-1]}".lower()

    suggestions = []
    candidate = base
    counter = 0

    while len(suggestions) < 3:
        if not User.objects.filter(username__iexact=candidate).exists():
            suggestions.append(candidate)
        counter += 1
        candidate = f"{base}{counter}"

    return JsonResponse({"suggestions": suggestions})


@require_GET
def check_student_id_availability(request):
    """
    AJAX endpoint: validate format + check uniqueness of student ID.
    GET /accounts/check-student-id/?student_id=001/BSC-B1/2022
    """
    from .validators import validate_student_id
    from django.core.exceptions import ValidationError

    sid = request.GET.get("student_id", "").strip()
    if not sid:
        return JsonResponse({"valid": False, "reason": "Student ID is required."})

    try:
        validate_student_id(sid)
    except ValidationError as e:
        return JsonResponse({"valid": False, "reason": str(e.messages[0])})

    exists = User.objects.filter(student_id__iexact=sid).exists()
    if exists:
        return JsonResponse({"valid": False, "reason": "This Student ID is already registered."})

    return JsonResponse({"valid": True})
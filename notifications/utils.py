"""
notifications/utils.py
Central notification dispatch utility.
Handles both in-system and email notifications.
"""

from django.conf import settings
from django.core.mail import send_mail


def notify(
    recipient,
    notification_type: str,
    title: str,
    message: str,
    link: str = "",
    priority: str = "normal",
    send_email: bool = True,
    object_id: int = None,
    object_repr: str = "",
):
    """
    Create an in-system notification and optionally send an email.

    Usage:
        from notifications.utils import notify
        notify(
            recipient=user,
            notification_type="proposal_approved",
            title="Your Proposal Was Approved",
            message="Congratulations! Your proposal has been approved.",
            link="/proposals/my-proposal/",
        )
    """
    from .models import Notification, NotificationPreference

    # Create in-system notification
    notif = Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        message=message,
        priority=priority,
        link=link,
        object_id=object_id,
        object_repr=object_repr or title,
    )

    # Send email if requested and user preferences allow it
    if send_email:
        try:
            prefs, _ = NotificationPreference.objects.get_or_create(user=recipient)
            if _should_email(notification_type, prefs):
                _send_email_notification(recipient, title, message, link)
        except Exception:
            pass

    return notif


def notify_bulk(recipients, **kwargs):
    """Send same notification to multiple users."""
    notifications = []
    for recipient in recipients:
        notif = notify(recipient=recipient, **kwargs)
        notifications.append(notif)
    return notifications


def notify_role(role: str, **kwargs):
    """Send notification to all users with a specific role."""
    from accounts.models import User
    recipients = User.objects.filter(role=role, is_active=True)
    return notify_bulk(recipients, **kwargs)


def send_deadline_reminder(recipient, deadline_name: str, days_left: int, link: str = ""):
    """Send a deadline reminder notification."""
    urgency_map = {1: "urgent", 3: "high", 7: "normal"}
    priority    = urgency_map.get(days_left, "normal")

    notify(
        recipient=recipient,
        notification_type="deadline_reminder",
        title=f"Reminder: {deadline_name} in {days_left} day{'s' if days_left > 1 else ''}",
        message=(
            f"This is a reminder that '{deadline_name}' is due in "
            f"{days_left} day{'s' if days_left > 1 else ''}. "
            f"Please ensure you submit on time."
        ),
        link=link,
        priority=priority,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _should_email(notification_type: str, prefs) -> bool:
    """Check user preferences for this notification type."""
    mapping = {
        "proposal":  prefs.email_proposals,
        "defense":   prefs.email_defenses,
        "advisor":   prefs.email_advisors,
        "plagiarism": prefs.email_plagiarism,
        "deadline":  prefs.email_reminders,
    }
    for key, allowed in mapping.items():
        if key in notification_type:
            return allowed
    return prefs.email_general


def _send_email_notification(recipient, title: str, message: str, link: str = ""):
    """Send a formatted email notification."""
    frontend_url = getattr(settings, "FRONTEND_URL", "http://127.0.0.1:8000")
    full_link    = f"{frontend_url}{link}" if link else frontend_url

    email_body = (
        f"Dear {recipient.first_name},\n\n"
        f"{message}\n\n"
        f"{'View details: ' + full_link if link else ''}\n\n"
        f"---\n"
        f"ACT Research Management System\n"
        f"American College of Technology\n"
        f"This is an automated message. Please do not reply."
    )

    send_mail(
        subject=f"[ACT-RMS] {title}",
        message=email_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[recipient.email],
        fail_silently=True,
    )
"""
notifications/views.py
In-system notification views — inbox, mark read, preferences.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator

from .models import Notification, NotificationPreference


@login_required
def inbox(request):
    """Full notification inbox with pagination."""
    notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by("-created_at")

    filter_type = request.GET.get("type")
    if filter_type == "unread":
        notifications = notifications.filter(is_read=False)
    elif filter_type:
        notifications = notifications.filter(notification_type=filter_type)

    paginator   = Paginator(notifications, 20)
    page_obj    = paginator.get_page(request.GET.get("page", 1))
    unread_count = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()

    return render(request, "notifications/inbox.html", {
        "page_obj":         page_obj,
        "unread_count":     unread_count,
        "filter_type":      filter_type,
    })


@login_required
@require_POST
def mark_read(request, pk):
    """Mark a single notification as read."""
    notif = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notif.mark_read()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"status": "ok"})
    return redirect(notif.link or "notifications:inbox")


@login_required
@require_POST
def mark_all_read(request):
    """Mark all notifications as read."""
    from django.utils import timezone
    Notification.objects.filter(
        recipient=request.user, is_read=False
    ).update(is_read=True, read_at=timezone.now())
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"status": "ok"})
    return redirect("notifications:inbox")


@login_required
def unread_count(request):
    """AJAX endpoint — return unread notification count."""
    count = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()
    return JsonResponse({"count": count})


@login_required
def preferences(request):
    """Manage notification preferences."""
    prefs, _ = NotificationPreference.objects.get_or_create(user=request.user)

    if request.method == "POST":
        fields = [
            "email_proposals", "email_defenses", "email_advisors",
            "email_plagiarism", "email_reminders", "email_general",
            "system_proposals", "system_defenses", "system_advisors",
            "system_plagiarism", "system_reminders", "system_general",
        ]
        for field in fields:
            setattr(prefs, field, field in request.POST)
        prefs.save()
        from django.contrib import messages
        messages.success(request, "Notification preferences saved.")
        return redirect("notifications:preferences")

    return render(request, "notifications/preferences.html", {"prefs": prefs})
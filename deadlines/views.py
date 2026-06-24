"""
deadlines/views.py
Admin: create/manage deadlines, review per-student submissions, take action.
Student/Other roles: view relevant deadlines and their own status.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone

from .models import Deadline, DeadlineSubmission
from .forms import DeadlineForm, SubmissionActionForm
from .services import sync_submissions_for_deadline, update_submission_statuses
from accounts.decorators import role_required, approved_required
from notifications.utils import notify


# ---------------------------------------------------------------------------
# Admin — Manage Deadlines
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def deadline_list(request):
    deadlines = Deadline.objects.select_related("department").order_by("-due_date")
    return render(request, "deadlines/deadline_list.html", {"deadlines": deadlines})


@login_required
@role_required("admin")
def deadline_create(request):
    form = DeadlineForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        deadline = form.save(commit=False)
        deadline.created_by = request.user
        deadline.save()
        sync_submissions_for_deadline(deadline)
        messages.success(
            request,
            f"Deadline '{deadline.title}' created for {deadline.department.name}."
        )
        return redirect("deadlines:list")
    return render(request, "deadlines/deadline_form.html", {"form": form, "editing": False})


@login_required
@role_required("admin")
def deadline_edit(request, pk):
    deadline = get_object_or_404(Deadline, pk=pk)
    form = DeadlineForm(request.POST or None, instance=deadline)
    if request.method == "POST" and form.is_valid():
        form.save()
        sync_submissions_for_deadline(deadline)
        messages.success(request, "Deadline updated successfully.")
        return redirect("deadlines:list")
    return render(request, "deadlines/deadline_form.html", {
        "form": form, "editing": True, "deadline": deadline,
    })


@login_required
@role_required("admin")
def deadline_delete(request, pk):
    deadline = get_object_or_404(Deadline, pk=pk)
    if request.method == "POST":
        title = deadline.title
        deadline.delete()
        messages.success(request, f"Deadline '{title}' deleted.")
        return redirect("deadlines:list")
    return render(request, "deadlines/deadline_confirm_delete.html", {"deadline": deadline})


@login_required
@role_required("admin")
def submission_list(request, pk):
    """Admin reviews every student's submission status for one deadline."""
    deadline = get_object_or_404(Deadline, pk=pk)

    # Refresh statuses live when admin opens this page
    sync_submissions_for_deadline(deadline)
    update_submission_statuses(deadline)

    status_filter = request.GET.get("status")
    submissions = deadline.submissions.select_related("student").order_by("student__first_name")
    if status_filter:
        submissions = submissions.filter(status=status_filter)

    return render(request, "deadlines/submission_list.html", {
        "deadline": deadline,
        "submissions": submissions,
        "status_choices": DeadlineSubmission.Status.choices,
        "active_status": status_filter,
    })


@login_required
@role_required("admin")
def submission_action(request, sub_pk):
    """Admin accepts late / rejects / extends a single student's submission."""
    submission = get_object_or_404(DeadlineSubmission, pk=sub_pk)

    if request.method == "POST":
        form = SubmissionActionForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data["action"]
            notes  = form.cleaned_data.get("notes", "")

            if action == "accept_late":
                submission.admin_action = DeadlineSubmission.AdminAction.ACCEPTED_LATE
                submission.status       = DeadlineSubmission.Status.ON_TIME
                msg_title = "Late Submission Accepted"
                msg_body  = (
                    f"Your late submission for '{submission.deadline.title}' "
                    f"has been accepted by the administrator."
                )

            elif action == "reject":
                submission.admin_action = DeadlineSubmission.AdminAction.REJECTED
                msg_title = "Submission Rejected"
                msg_body  = (
                    f"Your submission for '{submission.deadline.title}' was rejected. "
                    f"Reason: {notes or 'See administrator for details.'}"
                )

            elif action == "extend":
                ext_date = form.cleaned_data.get("extended_date")
                if not ext_date:
                    messages.error(request, "Please provide an extended date.")
                    return redirect("deadlines:submission_list", pk=submission.deadline.pk)
                submission.admin_action  = DeadlineSubmission.AdminAction.EXTENDED
                submission.extended_date = ext_date
                submission.status        = DeadlineSubmission.Status.PENDING
                msg_title = "Deadline Extended"
                msg_body  = (
                    f"Your deadline for '{submission.deadline.title}' has been "
                    f"extended to {ext_date:%B %d, %Y %H:%M}."
                )

            submission.admin_notes = notes
            submission.reviewed_by = request.user
            submission.reviewed_at = timezone.now()
            submission.save()

            notify(
                recipient=submission.student,
                notification_type="deadline_reminder",
                title=msg_title,
                message=msg_body,
                link="/deadlines/my/",
                priority="high",
            )
            messages.success(request, f"Action recorded: {msg_title}")

    return redirect("deadlines:submission_list", pk=submission.deadline.pk)


# ---------------------------------------------------------------------------
# Student / General — View Deadlines
# ---------------------------------------------------------------------------

@login_required
@approved_required
def my_deadlines(request):
    """
    Student: deadlines for their department + their own submission status.
    Other roles: read-only view of all active deadlines.
    """
    user = request.user

    if user.is_student:
        deadlines = Deadline.objects.filter(
            department=user.department, is_active=True
        ).order_by("due_date")

        # Make sure this student has a row, and it's up to date
        rows = []
        for d in deadlines:
            sub, _ = DeadlineSubmission.objects.get_or_create(
                deadline=d, student=user,
                defaults={"status": DeadlineSubmission.Status.PENDING},
            )
            rows.append({"deadline": d, "submission": sub})

        return render(request, "deadlines/my_deadlines.html", {
            "rows": rows, "is_student": True,
        })

    # Non-student roles — simple read-only list
    deadlines = Deadline.objects.filter(is_active=True).select_related("department").order_by("due_date")
    return render(request, "deadlines/my_deadlines.html", {
        "rows": [{"deadline": d, "submission": None} for d in deadlines],
        "is_student": False,
    })
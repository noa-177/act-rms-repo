"""
progress/views.py
Student progress tracking — milestones, submissions, advisor review.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone

from .models import ResearchMilestone, ProgressNote
from accounts.decorators import role_required, approved_required
from accounts.models import User, ActivityLog
from notifications.utils import notify


# ---------------------------------------------------------------------------
# Student Progress Dashboard
# ---------------------------------------------------------------------------

@login_required
@approved_required
def my_progress(request):
    """
    Student sees their own milestone timeline.
    Advisor/Admin sees a student's progress when visiting with ?student=pk.
    """
    user        = request.user
    student_pk  = request.GET.get("student")

    if student_pk and (user.is_advisor or user.is_admin_role or user.is_superuser):
        student = get_object_or_404(User, pk=student_pk, role="student")
    else:
        student = user

    # Get or create all milestone records for the student
    milestones = _get_or_create_milestones(student)
    notes      = ProgressNote.objects.filter(student=student).select_related("author", "milestone")

    if not (user.is_advisor or user.is_admin_role or user.is_superuser):
        notes = notes.filter(is_private=False)

    completed   = milestones.filter(status="approved").count()
    total       = milestones.count()
    percentage  = int((completed / total) * 100) if total > 0 else 0

    return render(request, "progress/my_progress.html", {
        "student":    student,
        "milestones": milestones.order_by("milestone_type"),
        "notes":      notes,
        "completed":  completed,
        "total":      total,
        "percentage": percentage,
        "is_own":     student == user,
    })


@login_required
@approved_required
def submit_milestone(request, milestone_pk):
    """Student submits a milestone with optional file evidence."""
    milestone = get_object_or_404(
        ResearchMilestone, pk=milestone_pk, student=request.user
    )

    if milestone.status == ResearchMilestone.Status.APPROVED:
        messages.info(request, "This milestone is already approved.")
        return redirect("progress:my_progress")

    if request.method == "POST":
        file   = request.FILES.get("file")
        notes  = request.POST.get("student_notes", "")

        milestone.student_notes = notes
        milestone.status        = ResearchMilestone.Status.SUBMITTED
        milestone.submitted_at  = timezone.now()

        if file:
            milestone.file      = file
            milestone.file_size = file.size

        milestone.save()

        # Notify advisor if assigned
        _notify_advisor_milestone(request.user, milestone)

        _log(request.user, ActivityLog.ActionType.MILESTONE_UPDATE,
             request, object_id=milestone.pk,
             object_repr=milestone.get_milestone_type_display())

        messages.success(
            request,
            f"'{milestone.get_milestone_type_display()}' submitted for review."
        )
        return redirect("progress:my_progress")

    return render(request, "progress/submit_milestone.html", {
        "milestone": milestone,
    })


@login_required
@role_required("advisor", "admin")
def review_milestone(request, milestone_pk):
    """Advisor reviews and approves/requests revision on a milestone."""
    milestone = get_object_or_404(ResearchMilestone, pk=milestone_pk)

    if request.method == "POST":
        action   = request.POST.get("action")
        comments = request.POST.get("reviewer_comments", "")

        milestone.reviewer          = request.user
        milestone.reviewer_comments = comments

        if action == "approve":
            milestone.status      = ResearchMilestone.Status.APPROVED
            milestone.approved_at = timezone.now()
            notify(
                recipient         = milestone.student,
                notification_type = "milestone_reviewed",
                title             = f"Milestone Approved: {milestone.get_milestone_type_display()}",
                message           = (
                    f"Your milestone '{milestone.get_milestone_type_display()}' "
                    f"has been approved by {request.user.get_full_name()}."
                    + (f"\n\nComments: {comments}" if comments else "")
                ),
                link     = "/progress/",
                priority = "normal",
            )
            messages.success(request, "Milestone approved.")

        elif action == "revision":
            milestone.status = ResearchMilestone.Status.REVISION_REQUIRED
            notify(
                recipient         = milestone.student,
                notification_type = "milestone_reviewed",
                title             = f"Revision Required: {milestone.get_milestone_type_display()}",
                message           = (
                    f"Your milestone '{milestone.get_milestone_type_display()}' "
                    f"needs revision.\n\nComments: {comments}"
                ),
                link     = "/progress/",
                priority = "high",
            )
            messages.warning(request, "Revision required — student has been notified.")

        milestone.save()
        return redirect("progress:student_progress", student_pk=milestone.student.pk)

    return render(request, "progress/review_milestone.html", {
        "milestone": milestone,
    })


@login_required
@role_required("advisor", "admin")
def student_progress(request, student_pk):
    """Advisor views a specific student's progress."""
    student    = get_object_or_404(User, pk=student_pk, role="student")
    milestones = _get_or_create_milestones(student)
    notes      = ProgressNote.objects.filter(student=student).select_related("author")

    completed  = milestones.filter(status="approved").count()
    total      = milestones.count()
    percentage = int((completed / total) * 100) if total > 0 else 0

    if request.method == "POST" and "add_note" in request.POST:
        content    = request.POST.get("content", "").strip()
        is_private = request.POST.get("is_private") == "on"
        if content:
            ProgressNote.objects.create(
                student    = student,
                author     = request.user,
                content    = content,
                is_private = is_private,
            )
            if not is_private:
                notify(
                    recipient         = student,
                    notification_type = "advisor_comment",
                    title             = "New Note from Your Advisor",
                    message           = content[:200],
                    link              = "/progress/",
                )
            messages.success(request, "Note added.")
            return redirect("progress:student_progress", student_pk=student_pk)

    return render(request, "progress/student_progress.html", {
        "student":    student,
        "milestones": milestones.order_by("milestone_type"),
        "notes":      notes,
        "completed":  completed,
        "total":      total,
        "percentage": percentage,
    })


@login_required
@role_required("advisor", "admin")
def all_students_progress(request):
    """Advisor sees overview of all their students."""
    user = request.user

    if user.is_admin_role or user.is_superuser:
        students = User.objects.filter(role="student", is_active=True)
    else:
        # Advisor sees students with approved proposals assigned to them
        from proposals.models import Proposal
        student_ids = Proposal.objects.filter(
            advisor=user
        ).values_list("student_id", flat=True)
        students = User.objects.filter(pk__in=student_ids)

    student_data = []
    for student in students:
        milestones  = ResearchMilestone.objects.filter(student=student)
        completed   = milestones.filter(status="approved").count()
        total       = milestones.count() or 1
        percentage  = int((completed / total) * 100)
        student_data.append({
            "student":    student,
            "completed":  completed,
            "total":      total,
            "percentage": percentage,
            "milestones": milestones,
        })

    return render(request, "progress/all_students.html", {
        "student_data": student_data,
    })


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

MILESTONE_TYPES = [
    m[0] for m in ResearchMilestone.MilestoneType.choices
]


def _get_or_create_milestones(student):
    """Ensure all milestone types exist for a student."""
    existing = set(
        ResearchMilestone.objects.filter(
            student=student
        ).values_list("milestone_type", flat=True)
    )
    to_create = [
        ResearchMilestone(student=student, milestone_type=mt)
        for mt in MILESTONE_TYPES
        if mt not in existing
    ]
    if to_create:
        ResearchMilestone.objects.bulk_create(to_create)
    return ResearchMilestone.objects.filter(student=student)


def _notify_advisor_milestone(student, milestone):
    """Notify assigned advisor of milestone submission."""
    from proposals.models import Proposal
    proposal = Proposal.objects.filter(student=student, advisor__isnull=False).first()
    if proposal and proposal.advisor:
        notify(
            recipient         = proposal.advisor,
            notification_type = "milestone_submitted",
            title             = "Student Milestone Submitted",
            message           = (
                f"{student.get_full_name()} submitted: "
                f"'{milestone.get_milestone_type_display()}'"
            ),
            link     = f"/progress/student/{student.pk}/",
            priority = "normal",
        )


def _log(user, action, request, **kwargs):
    ip = (
        request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        or request.META.get("REMOTE_ADDR")
    )
    ActivityLog.objects.create(
        user=user, action=action,
        ip_address=ip,
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
        **kwargs,
    )
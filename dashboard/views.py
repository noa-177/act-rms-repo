"""
dashboard/views.py
Role-aware dashboard views — each role sees
a tailored dashboard with relevant data.
"""

import json
from datetime import timedelta

from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.db.models.functions import TruncDay
from django.utils import timezone
from django.core.paginator import Paginator
from django.conf import settings

from repository.models import Thesis, Department
from plagiarism.models import PlagiarismReport
from proposals.models import Proposal, ProposalExaminerAssignment
from accounts.models import User, ActivityLog
from accounts.decorators import approved_required
from notifications.models import Notification


@login_required
@approved_required
def home(request):
    """Route to correct dashboard based on user role."""
    user = request.user

    if user.is_admin_role or user.is_superuser:
        return admin_dashboard(request)
    elif user.is_advisor:
        return advisor_dashboard(request)
    elif user.is_examiner:
        return examiner_dashboard(request)
    else:
        return student_dashboard(request)


# ─────────────────────────────────────────────────────────────
# ADMIN DASHBOARD
# ─────────────────────────────────────────────────────────────

def admin_dashboard(request):
    now           = timezone.now()
    thirty_days   = now - timedelta(days=30)

    # Core stats
    approved_count = Thesis.objects.filter(status="approved").count()
    pending_thesis = Thesis.objects.filter(status="pending").count()
    pending_proposals = Proposal.objects.filter(
        status__in=["submitted", "resubmitted"]
    ).count()
    total_users    = User.objects.filter(is_active=True).count()
    flagged_count  = PlagiarismReport.objects.filter(is_flagged=True).count()
    pending_users  = User.objects.filter(
        is_approved=False, is_active=True
    ).count()

    # Charts
    upload_trend = list(
        Thesis.objects.filter(created_at__gte=thirty_days)
        .annotate(day=TruncDay("created_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    trend_labels = [r["day"].strftime("%Y-%m-%d") for r in upload_trend]
    trend_data   = [r["count"] for r in upload_trend]

    dept_data = list(
        Thesis.objects.filter(status="approved")
        .values("department__name")
        .annotate(count=Count("id"))
        .order_by("-count")[:8]
    )
    dept_labels = [d["department__name"] or "Unknown" for d in dept_data]
    dept_counts = [d["count"] for d in dept_data]

    year_data = list(
        Thesis.objects.filter(status="approved")
        .values("year")
        .annotate(count=Count("id"))
        .order_by("year")
    )
    year_labels = [str(y["year"]) for y in year_data]
    year_counts = [y["count"] for y in year_data]

    status_data = list(
        Thesis.objects.values("status")
        .annotate(count=Count("id"))
    )
    status_labels = [s["status"].replace("_", " ").title() for s in status_data]
    status_counts = [s["count"] for s in status_data]

    # Lists
    recent_uploads    = Thesis.objects.filter(
        status="approved"
    ).select_related("department").order_by("-created_at")[:6]

    most_viewed       = Thesis.objects.filter(
        status="approved"
    ).order_by("-view_count")[:5]

    pending_user_list = User.objects.filter(
        is_approved=False, is_active=True
    ).order_by("-date_joined")[:5]

    recent_flagged    = PlagiarismReport.objects.filter(
        is_flagged=True
    ).select_related("thesis").order_by("-checked_at")[:5]

    pending_proposal_list = Proposal.objects.filter(
        status__in=["submitted", "resubmitted"]
    ).select_related("student", "department").order_by("created_at")[:5]

    return render(request, "dashboard/admin.html", {
        # Stats
        "approved_count":       approved_count,
        "pending_thesis":       pending_thesis,
        "pending_proposals":    pending_proposals,
        "total_users":          total_users,
        "flagged_count":        flagged_count,
        "pending_users":        pending_users,
        # Lists
        "recent_uploads":       recent_uploads,
        "most_viewed":          most_viewed,
        "pending_user_list":    pending_user_list,
        "recent_flagged":       recent_flagged,
        "pending_proposal_list": pending_proposal_list,
        # Charts
        "trend_labels":   json.dumps(trend_labels),
        "trend_data":     json.dumps(trend_data),
        "dept_labels":    json.dumps(dept_labels),
        "dept_counts":    json.dumps(dept_counts),
        "year_labels":    json.dumps(year_labels),
        "year_counts":    json.dumps(year_counts),
        "status_labels":  json.dumps(status_labels),
        "status_counts":  json.dumps(status_counts),
    })


# ─────────────────────────────────────────────────────────────
# STUDENT DASHBOARD
# ─────────────────────────────────────────────────────────────

def student_dashboard(request):
    user = request.user

    # My proposals
    my_proposals = Proposal.objects.filter(
        student=user
    ).order_by("-created_at")[:3]

    latest_proposal = my_proposals.first()

    # My milestones
    from progress.models import ResearchMilestone
    milestones = ResearchMilestone.objects.filter(
        student=user
    ).order_by("milestone_type")

    completed   = milestones.filter(status="approved").count()
    total       = milestones.count() or 1
    percentage  = int((completed / total) * 100)

    pending_milestones = milestones.filter(
        status__in=["pending", "revision_required"]
    )[:3]

    # My thesis
    my_thesis = Thesis.objects.filter(
        uploaded_by=user
    ).order_by("-created_at")[:3]

    # Upcoming defenses
    from defense.models import ProposalDefense, FinalDefense
    from django.utils import timezone
    upcoming_prop_defense = ProposalDefense.objects.filter(
        proposal__student=user,
        defense_date__gte=timezone.now().date(),
    ).order_by("defense_date").first()

    upcoming_final_defense = FinalDefense.objects.filter(
        thesis__uploaded_by=user,
        defense_date__gte=timezone.now().date(),
    ).order_by("defense_date").first()

    # Recent notifications
    notifications = Notification.objects.filter(
        recipient=user, is_read=False
    ).order_by("-created_at")[:5]

    # Plagiarism status of latest thesis
    latest_plagiarism = None
    if my_thesis.exists():
        latest_plagiarism = my_thesis.first().plagiarism_reports.first()

    return render(request, "dashboard/student.html", {
        "my_proposals":           my_proposals,
        "latest_proposal":        latest_proposal,
        "milestones":             milestones,
        "pending_milestones":     pending_milestones,
        "completed":              completed,
        "total":                  total,
        "percentage":             percentage,
        "my_thesis":              my_thesis,
        "upcoming_prop_defense":  upcoming_prop_defense,
        "upcoming_final_defense": upcoming_final_defense,
        "notifications":          notifications,
        "latest_plagiarism":      latest_plagiarism,
    })


# ─────────────────────────────────────────────────────────────
# ADVISOR DASHBOARD
# ─────────────────────────────────────────────────────────────

def advisor_dashboard(request):
    user = request.user

    # My assigned students (through proposals)
    from proposals.models import Proposal
    my_proposals = Proposal.objects.filter(
        advisor=user
    ).select_related("student", "department")

    student_ids = my_proposals.values_list("student_id", flat=True)
    my_students = User.objects.filter(pk__in=student_ids)

    # Progress overview
    from progress.models import ResearchMilestone
    pending_reviews = ResearchMilestone.objects.filter(
        student__in=my_students,
        status="submitted"
    ).select_related("student")[:5]

    # Students needing attention
    struggling = []
    for student in my_students:
        ms    = ResearchMilestone.objects.filter(student=student)
        total = ms.count() or 1
        done  = ms.filter(status="approved").count()
        pct   = int((done / total) * 100)
        if pct < 50:
            struggling.append({"student": student, "percentage": pct})

    # Approved proposals awaiting advisor action
    awaiting_advisor = my_proposals.filter(status="approved")[:5]

    # Recent activity on my students
    recent_submissions = ResearchMilestone.objects.filter(
        student__in=my_students,
        status="submitted"
    ).select_related("student").order_by("-submitted_at")[:8]

    # Stats
    total_students    = my_students.count()
    approved_proposals = my_proposals.filter(status="approved").count()

    return render(request, "dashboard/advisor.html", {
        "my_proposals":       my_proposals,
        "my_students":        my_students,
        "pending_reviews":    pending_reviews,
        "struggling":         struggling,
        "awaiting_advisor":   awaiting_advisor,
        "recent_submissions": recent_submissions,
        "total_students":     total_students,
        "approved_proposals": approved_proposals,
    })


# ─────────────────────────────────────────────────────────────
# EXAMINER DASHBOARD
# ─────────────────────────────────────────────────────────────

def examiner_dashboard(request):
    user = request.user

    # Assigned proposals
    assignments = ProposalExaminerAssignment.objects.filter(
        examiner=user, is_active=True
    ).select_related("proposal__student", "proposal__department")

    pending_reviews = assignments.filter(has_reviewed=False)
    completed_reviews = assignments.filter(has_reviewed=True)

    # Assigned defenses
    from defense.models import ProposalDefense, FinalDefense
    my_prop_defenses = ProposalDefense.objects.filter(
        Q(internal_examiner=user) | Q(external_examiner=user)
    ).select_related("proposal__student").order_by("-defense_date")[:5]

    my_final_defenses = FinalDefense.objects.filter(
        Q(internal_examiner=user) | Q(external_examiner=user)
    ).select_related("thesis").order_by("-defense_date")[:5]

    # Pending corrections to approve
    from defense.models import DefenseCorrection
    pending_corrections = DefenseCorrection.objects.filter(
        Q(final_defense__internal_examiner=user, internal_approved=False) |
        Q(final_defense__external_examiner=user, external_approved=False)
    ).select_related("final_defense__thesis")[:5]

    # Stats
    total_assigned   = assignments.count()
    total_reviewed   = completed_reviews.count()
    pending_count    = pending_reviews.count()

    return render(request, "dashboard/examiner.html", {
        "assignments":           assignments,
        "pending_reviews":       pending_reviews,
        "completed_reviews":     completed_reviews,
        "my_prop_defenses":      my_prop_defenses,
        "my_final_defenses":     my_final_defenses,
        "pending_corrections":   pending_corrections,
        "total_assigned":        total_assigned,
        "total_reviewed":        total_reviewed,
        "pending_count":         pending_count,
    })


# ─────────────────────────────────────────────────────────────
# ACTIVITY LOG
# ─────────────────────────────────────────────────────────────

@login_required
def activity_log_view(request):
    user = request.user
    if user.is_admin_role or user.is_superuser:
        logs = ActivityLog.objects.select_related("user").order_by("-timestamp")
    else:
        logs = ActivityLog.objects.filter(user=user).order_by("-timestamp")

    paginator = Paginator(logs, settings.LOGS_PER_PAGE)
    page_obj  = paginator.get_page(request.GET.get("page", 1))
    return render(request, "dashboard/activity_log.html", {"page_obj": page_obj})
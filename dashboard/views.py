"""
dashboard/views.py
Role-aware dashboard views including Dean and Department Head routing.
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
from django.shortcuts import redirect

from repository.models import Thesis, Department
from plagiarism.models import PlagiarismReport
from proposals.models import Proposal, ProposalExaminerAssignment
from accounts.models import User, ActivityLog
from accounts.decorators import approved_required
from notifications.models import Notification


@login_required
@approved_required
def home(request):
    """Route each role to its tailored dashboard."""
    user = request.user

    if user.is_admin_role or user.is_superuser:
        return admin_dashboard(request)
    elif user.is_dean:
        return redirect("dept_admin:dean_dashboard")
    elif user.is_dept_head:
        return redirect("dept_admin:dashboard")
    elif user.is_advisor:
        return advisor_dashboard(request)
    elif user.is_examiner:
        return examiner_dashboard(request)
    else:
        return student_dashboard(request)


# ---------------------------------------------------------------------------
# ADMIN DASHBOARD
# ---------------------------------------------------------------------------

def admin_dashboard(request):
    now         = timezone.now()
    thirty_days = now - timedelta(days=30)

    approved_count    = Thesis.objects.filter(status="approved").count()
    pending_thesis    = Thesis.objects.filter(status="pending").count()
    pending_proposals = Proposal.objects.filter(
        status__in=["submitted_to_advisor", "advisor_approved", "under_review"]
    ).count()
    total_users    = User.objects.filter(is_active=True).count()
    flagged_count  = PlagiarismReport.objects.filter(is_flagged=True).count()
    pending_users  = User.objects.filter(is_approved=False, is_active=True).count()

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

    # Per-program breakdown
    all_students = User.objects.filter(role="student", is_active=True)
    program_counts = {
        "BSC-CS": sum(1 for s in all_students if s.program_type == "bsc_cs"),
        "BSC-BA": sum(1 for s in all_students if s.program_type == "bsc_ba"),
        "MSC-CS": sum(1 for s in all_students if s.program_type == "msc_cs"),
        "MSC-BA": sum(1 for s in all_students if s.program_type == "msc_ba"),
    }

    recent_uploads        = Thesis.objects.filter(status="approved").order_by("-created_at")[:6]
    pending_user_list     = User.objects.filter(is_approved=False, is_active=True).order_by("-date_joined")[:5]
    recent_flagged        = PlagiarismReport.objects.filter(is_flagged=True).select_related("thesis").order_by("-checked_at")[:5]
    pending_proposal_list = Proposal.objects.filter(
        status__in=["submitted_to_advisor", "advisor_approved"]
    ).select_related("student", "department").order_by("created_at")[:5]

    return render(request, "dashboard/admin.html", {
        "approved_count":       approved_count,
        "pending_thesis":       pending_thesis,
        "pending_proposals":    pending_proposals,
        "total_users":          total_users,
        "flagged_count":        flagged_count,
        "pending_users":        pending_users,
        "recent_uploads":       recent_uploads,
        "pending_user_list":    pending_user_list,
        "recent_flagged":       recent_flagged,
        "pending_proposal_list": pending_proposal_list,
        "program_counts":       program_counts,
        "trend_labels":         json.dumps(trend_labels),
        "trend_data":           json.dumps(trend_data),
        "dept_labels":          json.dumps(dept_labels),
        "dept_counts":          json.dumps(dept_counts),
        "program_labels":       json.dumps(list(program_counts.keys())),
        "program_values":       json.dumps(list(program_counts.values())),
    })


# ---------------------------------------------------------------------------
# STUDENT DASHBOARD
# ---------------------------------------------------------------------------

def student_dashboard(request):
    user = request.user

    my_proposals = Proposal.objects.filter(student=user).order_by("-created_at")[:3]
    latest_proposal = my_proposals.first()

    from progress.models import ResearchMilestone
    milestones   = ResearchMilestone.objects.filter(student=user).order_by("milestone_type")
    completed    = milestones.filter(status="approved").count()
    total_ms     = milestones.count() or 1
    percentage   = int((completed / total_ms) * 100)
    pending_ms   = milestones.filter(status__in=["pending", "revision_required"])[:3]

    my_thesis = Thesis.objects.filter(uploaded_by=user).order_by("-created_at")[:3]

    from defense.models import ProposalDefense, FinalDefense
    upcoming_prop_defense  = ProposalDefense.objects.filter(
        proposal__student=user, defense_date__gte=timezone.now().date(),
    ).order_by("defense_date").first()
    upcoming_final_defense = FinalDefense.objects.filter(
        thesis__uploaded_by=user, defense_date__gte=timezone.now().date(),
    ).order_by("defense_date").first()

    notifications = Notification.objects.filter(
        recipient=user, is_read=False
    ).order_by("-created_at")[:5]

    from chapters.models import DocumentPackage
    phase1_package = DocumentPackage.objects.filter(
        student=user, package_type="phase1"
    ).order_by("-version").first()
    final_package = DocumentPackage.objects.filter(
        student=user, package_type="final"
    ).order_by("-version").first()

    return render(request, "dashboard/student.html", {
        "my_proposals":           my_proposals,
        "latest_proposal":        latest_proposal,
        "milestones":             milestones,
        "pending_milestones":     pending_ms,
        "completed":              completed,
        "total":                  total_ms,
        "percentage":             percentage,
        "my_thesis":              my_thesis,
        "upcoming_prop_defense":  upcoming_prop_defense,
        "upcoming_final_defense": upcoming_final_defense,
        "notifications":          notifications,
        "phase1_package":         phase1_package,
        "final_package":          final_package,
    })


# ---------------------------------------------------------------------------
# ADVISOR DASHBOARD
# ---------------------------------------------------------------------------

def advisor_dashboard(request):
    user = request.user

    my_proposals = Proposal.objects.filter(advisor=user).select_related("student", "department")
    student_ids  = my_proposals.values_list("student_id", flat=True)
    my_students  = User.objects.filter(pk__in=student_ids)

    from progress.models import ResearchMilestone
    pending_reviews = ResearchMilestone.objects.filter(
        student__in=my_students, status="submitted"
    ).select_related("student")[:5]

    struggling = []
    for student in my_students:
        ms    = ResearchMilestone.objects.filter(student=student)
        total = ms.count() or 1
        done  = ms.filter(status="approved").count()
        pct   = int((done / total) * 100)
        if pct < 50:
            struggling.append({"student": student, "percentage": pct})

    # Packages awaiting advisor review
    from chapters.models import DocumentPackage
    pending_packages = DocumentPackage.objects.filter(
        proposal__advisor=user, status="submitted"
    ).select_related("student", "proposal")[:5]

    return render(request, "dashboard/advisor.html", {
        "my_proposals":     my_proposals,
        "my_students":      my_students,
        "pending_reviews":  pending_reviews,
        "struggling":       struggling,
        "pending_packages": pending_packages,
        "total_students":   my_students.count(),
        "approved_proposals": my_proposals.filter(status="approved").count(),
    })


# ---------------------------------------------------------------------------
# EXAMINER DASHBOARD
# ---------------------------------------------------------------------------

def examiner_dashboard(request):
    user = request.user

    assignments       = ProposalExaminerAssignment.objects.filter(
        examiner=user, is_active=True
    ).select_related("proposal__student", "proposal__department")
    pending_reviews   = assignments.filter(has_reviewed=False)
    completed_reviews = assignments.filter(has_reviewed=True)

    from defense.models import ProposalDefense, FinalDefense
    from django.db.models import Q
    my_prop_defenses  = ProposalDefense.objects.filter(
        Q(internal_examiner=user) | Q(external_examiner=user)
    ).select_related("proposal__student").order_by("-defense_date")[:5]
    my_final_defenses = FinalDefense.objects.filter(
        Q(internal_examiner=user) | Q(external_examiner=user)
    ).select_related("thesis").order_by("-defense_date")[:5]

    from defense.models import DefenseCorrection
    pending_corrections = DefenseCorrection.objects.filter(
        Q(final_defense__internal_examiner=user, internal_approved=False) |
        Q(final_defense__external_examiner=user, external_approved=False)
    ).select_related("final_defense__thesis")[:5]

    return render(request, "dashboard/examiner.html", {
        "assignments":         assignments,
        "pending_reviews":     pending_reviews,
        "completed_reviews":   completed_reviews,
        "my_prop_defenses":    my_prop_defenses,
        "my_final_defenses":   my_final_defenses,
        "pending_corrections": pending_corrections,
        "total_assigned":      assignments.count(),
        "total_reviewed":      completed_reviews.count(),
        "pending_count":       pending_reviews.count(),
    })


# ---------------------------------------------------------------------------
# ACTIVITY LOG
# ---------------------------------------------------------------------------

@login_required
def activity_log_view(request):
    user = request.user
    if user.is_admin_role or user.is_superuser:
        logs = ActivityLog.objects.select_related("user").order_by("-timestamp")
    else:
        logs = ActivityLog.objects.filter(user=user).order_by("-timestamp")

    paginator = Paginator(logs, getattr(settings, "LOGS_PER_PAGE", 50))
    page_obj  = paginator.get_page(request.GET.get("page", 1))
    return render(request, "dashboard/activity_log.html", {"page_obj": page_obj})
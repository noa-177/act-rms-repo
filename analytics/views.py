"""
analytics/views.py
System-wide analytics, reports, and statistics.
"""

import json
import csv
from datetime import timedelta
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.db.models import Count, Avg, Q
from django.db.models.functions import TruncMonth, TruncYear
from django.utils import timezone

from accounts.decorators import role_required, approved_required
from accounts.models import User
from repository.models import Thesis, Department, ResearchCategory
from proposals.models import Proposal, ProposalReview
from plagiarism.models import PlagiarismReport
from defense.models import ProposalDefense, FinalDefense
from progress.models import ResearchMilestone


@login_required
@role_required("admin", "advisor")
def overview(request):
    """Main analytics overview page."""
    now            = timezone.now()
    year_ago       = now - timedelta(days=365)
    thirty_days    = now - timedelta(days=30)

    # ── User Statistics ──────────────────────────────────────────
    total_users    = User.objects.filter(is_active=True).count()
    users_by_role  = list(
        User.objects.filter(is_active=True)
        .values("role")
        .annotate(count=Count("id"))
        .order_by("-count")
    )
    new_users_30d  = User.objects.filter(
        date_joined__gte=thirty_days, is_active=True
    ).count()

    # ── Thesis Statistics ─────────────────────────────────────────
    total_thesis       = Thesis.objects.count()
    approved_thesis    = Thesis.objects.filter(status="approved").count()
    pending_thesis     = Thesis.objects.filter(status="pending").count()
    approval_rate      = (
        round((approved_thesis / total_thesis) * 100, 1)
        if total_thesis else 0
    )

    # Thesis by department
    thesis_by_dept = list(
        Thesis.objects.filter(status="approved")
        .values("department__name")
        .annotate(count=Count("id"))
        .order_by("-count")[:10]
    )

    # Thesis by year
    thesis_by_year = list(
        Thesis.objects.filter(status="approved")
        .values("year")
        .annotate(count=Count("id"))
        .order_by("year")
    )

    # Monthly uploads (last 12 months)
    monthly_uploads = list(
        Thesis.objects.filter(created_at__gte=year_ago)
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(count=Count("id"))
        .order_by("month")
    )

    # ── Proposal Statistics ───────────────────────────────────────
    total_proposals    = Proposal.objects.count()
    approved_proposals = Proposal.objects.filter(status="approved").count()
    proposal_rate      = (
        round((approved_proposals / total_proposals) * 100, 1)
        if total_proposals else 0
    )

    proposals_by_status = list(
        Proposal.objects.values("status")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    # ── Plagiarism Statistics ─────────────────────────────────────
    total_checks   = PlagiarismReport.objects.filter(
        status="completed"
    ).count()
    flagged_count  = PlagiarismReport.objects.filter(is_flagged=True).count()
    flag_rate      = (
        round((flagged_count / total_checks) * 100, 1)
        if total_checks else 0
    )
    avg_similarity = PlagiarismReport.objects.filter(
        status="completed"
    ).aggregate(avg=Avg("similarity_score"))["avg"] or 0

    # Risk distribution
    low_risk    = PlagiarismReport.objects.filter(
        status="completed", similarity_score__lt=15
    ).count()
    medium_risk = PlagiarismReport.objects.filter(
        status="completed",
        similarity_score__gte=15,
        similarity_score__lt=30
    ).count()
    high_risk   = PlagiarismReport.objects.filter(
        status="completed", similarity_score__gte=30
    ).count()

    # ── Defense Statistics ────────────────────────────────────────
    total_prop_defenses  = ProposalDefense.objects.count()
    passed_prop_defenses = ProposalDefense.objects.filter(result="pass").count()
    total_final_defenses = FinalDefense.objects.count()
    passed_final         = FinalDefense.objects.filter(result="pass").count()

    # ── Progress Statistics ───────────────────────────────────────
    avg_milestones = ResearchMilestone.objects.filter(
        status="approved"
    ).values("student").annotate(
        count=Count("id")
    ).aggregate(avg=Avg("count"))["avg"] or 0

    # ── Chart Data (JSON) ─────────────────────────────────────────
    dept_labels  = [d["department__name"] or "Unknown" for d in thesis_by_dept]
    dept_counts  = [d["count"] for d in thesis_by_dept]

    year_labels  = [str(y["year"]) for y in thesis_by_year]
    year_counts  = [y["count"] for y in thesis_by_year]

    month_labels = [r["month"].strftime("%b %Y") for r in monthly_uploads]
    month_counts = [r["count"] for r in monthly_uploads]

    role_labels  = [r["role"].replace("_", " ").title() for r in users_by_role]
    role_counts  = [r["count"] for r in users_by_role]

    status_labels = [r["status"].replace("_", " ").title() for r in proposals_by_status]
    status_counts = [r["count"] for r in proposals_by_status]

    context = {
        # User stats
        "total_users":    total_users,
        "new_users_30d":  new_users_30d,
        # Thesis stats
        "total_thesis":   total_thesis,
        "approved_thesis": approved_thesis,
        "pending_thesis": pending_thesis,
        "approval_rate":  approval_rate,
        # Proposal stats
        "total_proposals":    total_proposals,
        "approved_proposals": approved_proposals,
        "proposal_rate":      proposal_rate,
        # Plagiarism stats
        "total_checks":    total_checks,
        "flagged_count":   flagged_count,
        "flag_rate":       flag_rate,
        "avg_similarity":  round(avg_similarity, 1),
        "low_risk":        low_risk,
        "medium_risk":     medium_risk,
        "high_risk":       high_risk,
        # Defense stats
        "total_prop_defenses":  total_prop_defenses,
        "passed_prop_defenses": passed_prop_defenses,
        "total_final_defenses": total_final_defenses,
        "passed_final":         passed_final,
        # Chart JSON
        "dept_labels":    json.dumps(dept_labels),
        "dept_counts":    json.dumps(dept_counts),
        "year_labels":    json.dumps(year_labels),
        "year_counts":    json.dumps(year_counts),
        "month_labels":   json.dumps(month_labels),
        "month_counts":   json.dumps(month_counts),
        "role_labels":    json.dumps(role_labels),
        "role_counts":    json.dumps(role_counts),
        "status_labels":  json.dumps(status_labels),
        "status_counts":  json.dumps(status_counts),
        "plagiarism_risk_labels": json.dumps(["Low (0-15%)", "Medium (15-30%)", "High (30%+)"]),
        "plagiarism_risk_counts": json.dumps([low_risk, medium_risk, high_risk]),
    }
    return render(request, "analytics/overview.html", context)


@login_required
@role_required("admin")
def export_thesis_csv(request):
    """Export all thesis records as CSV."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="thesis_report.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "Title", "Authors", "Department", "Year",
        "Status", "Adviser", "Keywords",
        "View Count", "Upload Date", "Approved Date"
    ])

    for thesis in Thesis.objects.select_related(
        "department", "adviser"
    ).prefetch_related("authors", "keywords").order_by("-created_at"):
        writer.writerow([
            thesis.title,
            thesis.author_names,
            thesis.department.name if thesis.department else "",
            thesis.year,
            thesis.status,
            thesis.adviser.get_full_name() if thesis.adviser else "",
            ", ".join(k.name for k in thesis.keywords.all()),
            thesis.view_count,
            thesis.created_at.strftime("%Y-%m-%d"),
            thesis.approved_at.strftime("%Y-%m-%d") if thesis.approved_at else "",
        ])

    return response


@login_required
@role_required("admin")
def export_users_csv(request):
    """Export all users as CSV."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="users_report.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "Name", "Email", "Role", "Department",
        "Is Approved", "Date Joined", "Last Seen"
    ])

    for user in User.objects.select_related("department").order_by("-date_joined"):
        writer.writerow([
            user.get_full_name(),
            user.email,
            user.get_role_display(),
            user.department.name if user.department else "",
            "Yes" if user.is_approved else "No",
            user.date_joined.strftime("%Y-%m-%d"),
            user.last_seen.strftime("%Y-%m-%d") if user.last_seen else "",
        ])

    return response


@login_required
@role_required("admin")
def export_plagiarism_csv(request):
    """Export plagiarism report data as CSV."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="plagiarism_report.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "Thesis Title", "Author", "Department",
        "Similarity Score", "Is Flagged",
        "Documents Compared", "Status", "Checked At"
    ])

    for report in PlagiarismReport.objects.select_related(
        "thesis", "thesis__department"
    ).order_by("-checked_at"):
        writer.writerow([
            report.thesis.title,
            report.thesis.author_names,
            report.thesis.department.name if report.thesis.department else "",
            f"{report.similarity_score:.1f}%",
            "Yes" if report.is_flagged else "No",
            report.documents_compared,
            report.get_status_display(),
            report.checked_at.strftime("%Y-%m-%d %H:%M"),
        ])

    return response
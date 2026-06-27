"""
plagiarism/views.py
Unified plagiarism views — covers BOTH thesis and proposal reports,
with a toggle between the two, and a detailed comparison drill-down
showing matched document owners.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.conf import settings

from .models import PlagiarismReport
from .tasks import run_plagiarism_check
from repository.models import Thesis
from accounts.decorators import role_required, approved_required


@login_required
@role_required("admin", "internal_examiner", "external_examiner", "advisor")
def report_list(request):
    """
    Unified list — toggled between Thesis reports and Proposal reports
    via ?subject=thesis|proposal (defaults to thesis).
    """
    subject = request.GET.get("subject", "thesis")
    flagged_only = request.GET.get("flagged") == "1"

    if subject == "proposal":
        reports = PlagiarismReport.objects.filter(proposal__isnull=False).select_related(
            "proposal", "proposal__student", "proposal__department"
        )
    else:
        subject = "thesis"
        reports = PlagiarismReport.objects.filter(thesis__isnull=False).select_related(
            "thesis", "thesis__department", "thesis__uploaded_by"
        )

    if flagged_only:
        reports = reports.filter(is_flagged=True)

    reports = reports.order_by("-checked_at")

    thesis_total    = PlagiarismReport.objects.filter(thesis__isnull=False).count()
    thesis_flagged  = PlagiarismReport.objects.filter(thesis__isnull=False, is_flagged=True).count()
    proposal_total  = PlagiarismReport.objects.filter(proposal__isnull=False).count()
    proposal_flagged = PlagiarismReport.objects.filter(proposal__isnull=False, is_flagged=True).count()

    context = {
        "reports": reports,
        "subject": subject,
        "flagged_only": flagged_only,
        "thesis_total": thesis_total,
        "thesis_flagged": thesis_flagged,
        "proposal_total": proposal_total,
        "proposal_flagged": proposal_flagged,
        "total_count": thesis_total if subject == "thesis" else proposal_total,
        "flagged_count": thesis_flagged if subject == "thesis" else proposal_flagged,
    }
    return render(request, "plagiarism/report_list.html", context)


@login_required
@approved_required
def report_detail(request, report_pk):
    """
    Works for both thesis and proposal reports.
    Shows full comparison detail — including matched document owners.
    """
    report = get_object_or_404(PlagiarismReport, pk=report_pk)
    owner = report.subject_owner

    # Access control: admin/examiner/advisor always allowed;
    # the owning student may view their own report.
    if not (request.user.can_approve or request.user.is_advisor):
        if owner != request.user:
            messages.error(request, "You don't have permission to view this report.")
            return redirect("dashboard:home")

    matches = report.matches.select_related(
        "matched_thesis", "matched_thesis__uploaded_by", "matched_thesis__department",
        "matched_proposal", "matched_proposal__student", "matched_proposal__department",
    ).order_by("-overall_similarity")

    context = {
        "report": report,
        "owner": owner,
        "matches": matches,
        "threshold": settings.PLAGIARISM_THRESHOLD,
    }
    return render(request, "plagiarism/report_detail.html", context)


@login_required
@role_required("admin", "internal_examiner", "external_examiner")
@require_POST
def recheck_thesis(request, slug):
    """Trigger a manual re-check for a thesis."""
    thesis = get_object_or_404(Thesis, slug=slug)
    if not thesis.extracted_text:
        from repository.utils import extract_text_from_file
        text = extract_text_from_file(thesis.file.path)
        thesis.extracted_text = text
        thesis.save(update_fields=["extracted_text"])

    try:
        report_pk = run_plagiarism_check(thesis.pk, checked_by_pk=request.user.pk)
        messages.success(request, f"Plagiarism check completed. Report #{report_pk} generated.")
    except Exception as e:
        messages.error(request, f"Plagiarism check failed: {e}")

    return redirect("repository:thesis_detail", slug=slug)


@login_required
@role_required("admin", "internal_examiner", "external_examiner")
@require_POST
def recheck_proposal(request, pk):
    """Trigger a manual re-check for a proposal."""
    from proposals.models import Proposal
    from .tasks import run_proposal_plagiarism_check

    proposal = get_object_or_404(Proposal, pk=pk)
    try:
        report_pk = run_proposal_plagiarism_check(proposal.pk)
        messages.success(request, f"Plagiarism check completed. Report #{report_pk} generated.")
    except Exception as e:
        messages.error(request, f"Plagiarism check failed: {e}")

    return redirect("proposals:detail", pk=pk)
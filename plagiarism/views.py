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
@approved_required
def report_detail(request, report_pk):
    report = get_object_or_404(PlagiarismReport, pk=report_pk)
    thesis = report.thesis

    if not request.user.can_approve and thesis.uploaded_by != request.user:
        messages.error(request, "You don't have permission to view this report.")
        return redirect("repository:thesis_detail", slug=thesis.slug)

    matches = report.matches.select_related("matched_thesis").order_by("-overall_similarity")

    return render(request, "plagiarism/report_detail.html", {
        "report": report,
        "thesis": thesis,
        "matches": matches,
        "threshold": settings.PLAGIARISM_THRESHOLD,
    })


@login_required
@role_required("admin", "coordinator")
def report_list(request):
    reports = PlagiarismReport.objects.select_related(
        "thesis", "checked_by"
    ).order_by("-checked_at")

    flagged_only = request.GET.get("flagged") == "1"
    if flagged_only:
        reports = reports.filter(is_flagged=True)

    return render(request, "plagiarism/report_list.html", {
        "reports": reports,
        "flagged_only": flagged_only,
        "flagged_count": PlagiarismReport.objects.filter(is_flagged=True).count(),
        "total_count": PlagiarismReport.objects.count(),
    })


@login_required
@role_required("admin", "coordinator")
@require_POST
def recheck_thesis(request, slug):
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
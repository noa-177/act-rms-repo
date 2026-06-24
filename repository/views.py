import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import StreamingHttpResponse, HttpResponseForbidden, JsonResponse
from django.db.models import Q, F
from django.core.paginator import Paginator
from django.conf import settings
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import Thesis, Department, ResearchCategory, Bookmark, ThesisView, Citation
from .forms import ThesisUploadForm, ThesisSearchForm
from .utils import extract_text_from_file, generate_citation, get_page_count
from accounts.models import ActivityLog
from accounts.decorators import role_required, approved_required


@login_required
@approved_required
def thesis_list(request):
    form = ThesisSearchForm(request.GET or None)
    qs = Thesis.objects.filter(status=Thesis.Status.APPROVED).select_related(
        "department", "category"
    ).prefetch_related("authors", "keywords")

    if form.is_valid():
        q = form.cleaned_data.get("q", "")
        department = form.cleaned_data.get("department")
        category = form.cleaned_data.get("category")
        year = form.cleaned_data.get("year")
        sort = form.cleaned_data.get("sort") or "-created_at"

        if q:
            qs = qs.filter(
                Q(title__icontains=q) | Q(abstract__icontains=q)
                | Q(authors__first_name__icontains=q)
                | Q(authors__last_name__icontains=q)
                | Q(keywords__name__icontains=q)
            ).distinct()
            _log(request.user, ActivityLog.ActionType.SEARCH, request, extra_data={"query": q})

        if department:
            qs = qs.filter(department=department)
        if category:
            qs = qs.filter(category=category)
        if year:
            qs = qs.filter(year=year)
        qs = qs.order_by(sort)
    else:
        qs = qs.order_by("-created_at")

    paginator = Paginator(qs, settings.THESIS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    return render(request, "repository/thesis_list.html", {
        "form": form,
        "page_obj": page_obj,
        "total": paginator.count,
        "departments": Department.objects.all(),
        "categories": ResearchCategory.objects.all(),
    })


@login_required
@approved_required
def thesis_detail(request, slug):
    thesis = get_object_or_404(Thesis, slug=slug)

    if thesis.status != Thesis.Status.APPROVED:
        if not request.user.can_approve and thesis.uploaded_by != request.user:
            return HttpResponseForbidden("This thesis is not yet available.")

    thesis.increment_view()
    ThesisView.objects.create(thesis=thesis, user=request.user, ip_address=_get_ip(request))
    _log(request.user, ActivityLog.ActionType.VIEW_THESIS, request,
         object_id=thesis.pk, object_repr=thesis.title[:200])

    is_bookmarked = Bookmark.objects.filter(user=request.user, thesis=thesis).exists()

    citations = {}
    for style in Citation.Style:
        cit, _ = Citation.objects.get_or_create(
            thesis=thesis, style=style,
            defaults={"citation_text": generate_citation(thesis, style.value)},
        )
        citations[style.label] = cit.citation_text

    plagiarism_report = thesis.plagiarism_reports.order_by("-checked_at").first()

    return render(request, "repository/thesis_detail.html", {
        "thesis": thesis,
        "is_bookmarked": is_bookmarked,
        "citations": citations,
        "plagiarism_report": plagiarism_report,
        "related": Thesis.objects.filter(
            department=thesis.department, status=Thesis.Status.APPROVED
        ).exclude(pk=thesis.pk).order_by("-view_count")[:4],
    })


@login_required
@approved_required
def thesis_viewer(request, slug):
    thesis = get_object_or_404(Thesis, slug=slug, status=Thesis.Status.APPROVED)
    return render(request, "repository/thesis_viewer.html", {"thesis": thesis})


@login_required
@approved_required
@require_GET
def thesis_stream(request, slug):
    thesis = get_object_or_404(Thesis, slug=slug, status=Thesis.Status.APPROVED)
    file_path = thesis.file.path
    if not os.path.exists(file_path):
        return HttpResponseForbidden("File not found.")

    def file_iterator(path, chunk=8192):
        with open(path, "rb") as f:
            while True:
                data = f.read(chunk)
                if not data:
                    break
                yield data

    response = StreamingHttpResponse(file_iterator(file_path), content_type="application/pdf")
    response["Content-Length"] = os.path.getsize(file_path)
    response["Content-Disposition"] = 'inline; filename="thesis.pdf"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response["X-Frame-Options"] = "SAMEORIGIN"
    return response


@login_required
@approved_required
def thesis_upload(request):
    form = ThesisUploadForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        thesis = form.save(commit=False)
        thesis.uploaded_by = request.user
        thesis.status = Thesis.Status.PENDING
        thesis.save()
        form.save_m2m()
        form._save_keywords(thesis)

        from .models import ThesisAuthor
        ThesisAuthor.objects.get_or_create(thesis=thesis, user=request.user)

        try:
            text = extract_text_from_file(thesis.file.path)
            pages = get_page_count(thesis.file.path, thesis.file_type)
            thesis.extracted_text = text
            thesis.page_count = pages
            thesis.save(update_fields=["extracted_text", "page_count"])
        except Exception:
            pass

        try:
            from plagiarism.tasks import run_plagiarism_check
            run_plagiarism_check(thesis.pk)
        except Exception:
            pass

        _log(request.user, ActivityLog.ActionType.UPLOAD, request,
             object_id=thesis.pk, object_repr=thesis.title[:200])
        messages.success(request, "Thesis uploaded successfully! It is now pending review.")
        return redirect("repository:thesis_detail", slug=thesis.slug)

    return render(request, "repository/thesis_upload.html", {"form": form})


@login_required
def thesis_edit(request, slug):
    thesis = get_object_or_404(Thesis, slug=slug)
    if thesis.uploaded_by != request.user and not request.user.can_approve:
        return HttpResponseForbidden("You can only edit your own thesis.")
    form = ThesisUploadForm(
        request.POST or None, request.FILES or None,
        instance=thesis, user=request.user,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Thesis updated successfully.")
        return redirect("repository:thesis_detail", slug=thesis.slug)
    return render(request, "repository/thesis_upload.html", {"form": form, "editing": True, "thesis": thesis})


@login_required
@role_required("admin", "coordinator")
def approve_thesis(request, slug):
    thesis = get_object_or_404(Thesis, slug=slug)
    action = request.POST.get("action")
    notes = request.POST.get("review_notes", "")

    if action == "approve":
        thesis.status = Thesis.Status.APPROVED
        thesis.approved_at = timezone.now()
        _log(request.user, ActivityLog.ActionType.APPROVAL, request, object_id=thesis.pk)
        messages.success(request, "Thesis approved.")
    elif action == "reject":
        thesis.status = Thesis.Status.REJECTED
        _log(request.user, ActivityLog.ActionType.REJECTION, request, object_id=thesis.pk)
        messages.warning(request, "Thesis rejected.")
    else:
        messages.error(request, "Invalid action.")
        return redirect("repository:thesis_detail", slug=slug)

    thesis.reviewed_by = request.user
    thesis.review_notes = notes
    thesis.save()
    return redirect("repository:thesis_detail", slug=slug)


@login_required
def my_uploads(request):
    qs = Thesis.objects.filter(uploaded_by=request.user).order_by("-created_at")
    page_obj = Paginator(qs, 10).get_page(request.GET.get("page", 1))
    return render(request, "repository/my_uploads.html", {"page_obj": page_obj})


@login_required
@require_POST
def toggle_bookmark(request, slug):
    thesis = get_object_or_404(Thesis, slug=slug)
    bm, created = Bookmark.objects.get_or_create(user=request.user, thesis=thesis)
    if not created:
        bm.delete()
        bookmarked = False
    else:
        bookmarked = True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"bookmarked": bookmarked})
    return redirect("repository:thesis_detail", slug=slug)


@login_required
def my_bookmarks(request):
    bookmarks = Bookmark.objects.filter(user=request.user).select_related("thesis")
    return render(request, "repository/my_bookmarks.html", {"bookmarks": bookmarks})


@login_required
@role_required("admin", "coordinator")
def pending_queue(request):
    pending = Thesis.objects.filter(status=Thesis.Status.PENDING).order_by("created_at")
    return render(request, "repository/pending_queue.html", {"pending": pending})


def _log(user, action, request, **kwargs):
    ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")
    ActivityLog.objects.create(user=user, action=action, ip_address=ip,
                               user_agent=request.META.get("HTTP_USER_AGENT", ""), **kwargs)

def _get_ip(request):
    return request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")
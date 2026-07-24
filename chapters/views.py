"""
chapters/views.py
Chapter submission, advisor review, progress defense approval,
and chapter template management.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction

from .models import ChapterTemplate, DocumentPackage, ChapterFile, ProgressDefenseApproval
from .forms import (
    DocumentPackageSubmitForm, ChapterTemplateForm,
    ChapterTemplateCreateForm, ProgressApprovalForm,
)
from proposals.models import Proposal
from accounts.decorators import role_required, approved_required
from notifications.utils import notify, notify_bulk


# ---------------------------------------------------------------------------
# Student — Chapter Overview
# ---------------------------------------------------------------------------

@login_required
@approved_required
def chapter_overview(request, proposal_pk=None):
    """
    Student's main chapter tracking page.
    Shows Phase 1 and Phase 2 required chapters plus package submission status.
    """
    if proposal_pk:
        proposal = get_object_or_404(Proposal, pk=proposal_pk, student=request.user)
    else:
        proposal = (
            Proposal.objects.filter(student=request.user)
            .exclude(status__in=["draft", "rejected"])
            .order_by("-created_at")
            .first()
        )

    if not proposal:
        messages.warning(request, "You need an active proposal before submitting documentation.")
        return redirect("proposals:list")

    phase1_templates = ChapterTemplate.get_for_proposal(proposal, 1)
    phase2_templates = ChapterTemplate.get_for_proposal(proposal, 2)

    phase1_package = (
        DocumentPackage.objects.filter(proposal=proposal, package_type="phase1")
        .order_by("-version")
        .first()
    )
    final_package = (
        DocumentPackage.objects.filter(proposal=proposal, package_type="final")
        .order_by("-version")
        .first()
    )

    progress_approval = ProgressDefenseApproval.objects.filter(proposal=proposal).first()

    return render(request, "chapters/overview.html", {
        "proposal":           proposal,
        "phase1_templates":   phase1_templates,
        "phase2_templates":   phase2_templates,
        "phase1_package":     phase1_package,
        "final_package":      final_package,
        "progress_approval":  progress_approval,
        "can_submit_phase1":  not phase1_package or phase1_package.status == "revision_required",
        "can_submit_final":   (
            phase1_package and phase1_package.is_phase1_defense_ready and
            (not final_package or final_package.status == "revision_required")
        ),
    })


# ---------------------------------------------------------------------------
# Student — Submit Package
# ---------------------------------------------------------------------------

@login_required
@role_required("student")
def submit_package(request, proposal_pk, package_type):
    """
    Student submits all required chapters for a phase at once.
    package_type: 'phase1' or 'final'
    """
    proposal = get_object_or_404(Proposal, pk=proposal_pk, student=request.user)

    if package_type not in ["phase1", "final"]:
        messages.error(request, "Invalid package type.")
        return redirect("chapters:overview")

    if package_type == "final":
        p1 = DocumentPackage.objects.filter(
            proposal=proposal, package_type="phase1"
        ).first()
        if not p1 or not p1.is_phase1_defense_ready:
            messages.error(
                request,
                "Phase 1 must be fully approved before submitting the Final Package."
            )
            return redirect("chapters:overview_for", proposal_pk=proposal.pk)

    existing = (
        DocumentPackage.objects.filter(proposal=proposal, package_type=package_type)
        .order_by("-version")
        .first()
    )

    if existing and existing.status not in ["revision_required", "draft"]:
        messages.info(
            request,
            f"Your {existing.get_package_type_display()} is already {existing.get_status_display()}."
        )
        return redirect("chapters:package_detail", pk=existing.pk)

    phase     = 1 if package_type == "phase1" else 2
    templates = list(ChapterTemplate.get_for_proposal(proposal, phase))
    existing_files = list(existing.chapter_files.all()) if existing else []

    form = DocumentPackageSubmitForm(
        request.POST or None,
        request.FILES or None,
        chapter_templates=templates,
        existing_files=existing_files,
    )

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            version = (existing.version + 1) if existing else 1

            package = DocumentPackage.objects.create(
                student=request.user,
                proposal=proposal,
                package_type=package_type,
                status=DocumentPackage.Status.SUBMITTED,
                version=version,
                student_notes=form.cleaned_data.get("student_notes", ""),
                submitted_at=timezone.now(),
            )

            existing_map = {cf.chapter_template_id: cf for cf in existing_files}

            for template in templates:
                uploaded = request.FILES.get(f"chapter_{template.pk}")
                if uploaded:
                    ChapterFile.objects.create(
                        package=package,
                        chapter_template=template,
                        file=uploaded,
                    )
                elif template.pk in existing_map:
                    old = existing_map[template.pk]
                    ChapterFile.objects.create(
                        package=package,
                        chapter_template=template,
                        file=old.file,
                    )

        advisor = proposal.advisor
        if advisor:
            notify(
                recipient=advisor,
                notification_type="proposal_submitted",
                title=f"Document Package Submitted — {package.get_package_type_display()}",
                message=(
                    f"{request.user.get_full_name()} submitted their "
                    f"{package.get_package_type_display()} for '{proposal.title}'."
                ),
                link=f"/chapters/package/{package.pk}/",
                priority="high",
            )

        messages.success(
            request,
            f"{package.get_package_type_display()} (v{version}) submitted. "
            "Your advisor will review it shortly."
        )
        return redirect("chapters:package_detail", pk=package.pk)

    return render(request, "chapters/submit_package.html", {
        "proposal":     proposal,
        "form":         form,
        "templates":    templates,
        "package_type": package_type,
        "existing":     existing,
    })


# ---------------------------------------------------------------------------
# Package Detail
# ---------------------------------------------------------------------------

@login_required
@approved_required
def package_detail(request, pk):
    package = get_object_or_404(DocumentPackage, pk=pk)
    user    = request.user

    is_student = user == package.student
    is_advisor = user == package.proposal.advisor
    is_admin   = user.is_admin_role or user.is_superuser

    if not (is_student or is_advisor or is_admin):
        messages.error(request, "You do not have access to this package.")
        return redirect("dashboard:home")

    chapter_files = package.chapter_files.select_related(
        "chapter_template"
    ).order_by("chapter_template__order")

    return render(request, "chapters/package_detail.html", {
        "package":       package,
        "chapter_files": chapter_files,
        "is_student":    is_student,
        "is_advisor":    is_advisor,
        "is_admin":      is_admin,
    })


# ---------------------------------------------------------------------------
# Advisor — Review Package (no custom form — reads POST directly)
# ---------------------------------------------------------------------------

@login_required
@role_required("advisor")
def review_package(request, pk):
    """
    Advisor reviews a submitted document package.
    Per-chapter approval and notes are read directly from POST —
    no custom form class needed.
    """
    package = get_object_or_404(
        DocumentPackage, pk=pk, proposal__advisor=request.user
    )

    if package.status not in [
        DocumentPackage.Status.SUBMITTED,
        DocumentPackage.Status.REVISION_REQUIRED,
    ]:
        messages.info(request, f"This package is already {package.get_status_display()}.")
        return redirect("chapters:package_detail", pk=pk)

    chapter_files = list(
        package.chapter_files.select_related("chapter_template")
        .order_by("chapter_template__order")
    )

    if request.method == "POST":
        decision      = request.POST.get("overall_decision", "")
        advisor_notes = request.POST.get("advisor_notes", "").strip()

        if decision not in ["approved", "revision_required"]:
            messages.error(request, "Please select Approve or Request Revisions.")
            return render(request, "chapters/review_package.html", {
                "package": package, "chapter_files": chapter_files,
            })

        with transaction.atomic():
            # Save per-chapter notes and approval flag
            for cf in chapter_files:
                notes = request.POST.get(f"chapter_notes_{cf.pk}", "").strip()
                approved_str = request.POST.get(f"chapter_approved_{cf.pk}", "unknown")

                if approved_str == "true":
                    is_approved = True
                elif approved_str == "false":
                    is_approved = False
                else:
                    is_approved = None

                cf.advisor_notes = notes
                cf.is_approved   = is_approved
                cf.save()

            package.advisor_notes = advisor_notes

            if decision == "approved":
                package.status              = DocumentPackage.Status.ADVISOR_APPROVED
                package.advisor_approved_at = timezone.now()
                package.advisor_approved_by = request.user
            else:
                package.status = DocumentPackage.Status.REVISION_REQUIRED

            package.save()

        # Notify student
        if decision == "approved":
            msg_title = f"{package.get_package_type_display()} Approved"
            msg_body  = (
                f"Your {package.get_package_type_display()} for '{package.proposal.title}' "
                "has been approved by your advisor. "
                + (
                    "You may now await Phase 1 Defense scheduling."
                    if package.package_type == "phase1"
                    else (
                        f"Final Defense can be scheduled from "
                        f"{package.earliest_defense_date.strftime('%B %d, %Y')} onwards."
                        if package.earliest_defense_date else ""
                    )
                )
            )
            messages.success(request, "Package approved. Student has been notified.")
        else:
            msg_title = f"Revisions Required — {package.get_package_type_display()}"
            msg_body  = (
                f"Your advisor reviewed your {package.get_package_type_display()} "
                f"for '{package.proposal.title}' and requested revisions. "
                "Please check the chapter-by-chapter notes and resubmit."
            )
            messages.warning(request, "Revision request sent to student.")

        notify(
            recipient=package.student,
            notification_type="advisor_comment",
            title=msg_title,
            message=msg_body,
            link=f"/chapters/package/{package.pk}/",
            priority="high",
        )
        return redirect("chapters:package_detail", pk=pk)

    return render(request, "chapters/review_package.html", {
        "package":       package,
        "chapter_files": chapter_files,
    })


# ---------------------------------------------------------------------------
# Advisor — Approve Student for Progress Defense
# ---------------------------------------------------------------------------

@login_required
@role_required("advisor")
def approve_for_progress_defense(request, proposal_pk):
    proposal = get_object_or_404(Proposal, pk=proposal_pk, advisor=request.user)

    if hasattr(proposal, "progress_defense_approval"):
        messages.info(request, "Progress Defense approval already granted.")
        return redirect("proposals:detail", pk=proposal.pk)

    form = ProgressApprovalForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        ProgressDefenseApproval.objects.create(
            proposal=proposal,
            approved_by=request.user,
            notes=form.cleaned_data.get("notes", ""),
        )
        notify(
            recipient=proposal.student,
            notification_type="advisor_clearance",
            title="Approved for Progress Defense",
            message=(
                f"{request.user.get_full_name()} has confirmed you are ready for the "
                "Progress Defense. The administrator will schedule a date shortly."
            ),
            link=proposal.get_absolute_url(),
            priority="high",
        )
        from accounts.models import User
        admins = User.objects.filter(role="admin", is_active=True)
        notify_bulk(
            recipients=admins,
            notification_type="proposal_assigned",
            title="Student Ready for Progress Defense",
            message=(
                f"{proposal.student.get_full_name()} — '{proposal.title}' — "
                "has advisor clearance for Progress Defense."
            ),
            link=proposal.get_absolute_url(),
        )
        messages.success(
            request,
            "Student approved for Progress Defense. Admin has been notified."
        )
        return redirect("proposals:detail", pk=proposal.pk)

    return render(request, "chapters/progress_approval.html", {
        "proposal": proposal,
        "form":     form,
    })


# ---------------------------------------------------------------------------
# Admin / Dept Head — Manage Chapter Templates
# ---------------------------------------------------------------------------

@login_required
@approved_required
def manage_chapter_templates(request):
    user     = request.user
    is_admin = user.is_admin_role or user.is_superuser

    if is_admin:
        templates = ChapterTemplate.objects.select_related(
            "department"
        ).order_by("phase", "order")
    elif _is_dept_head(user):
        dept_templates = ChapterTemplate.objects.filter(
            department=user.department
        )
        global_templates = ChapterTemplate.objects.filter(department=None)
        templates = (dept_templates | global_templates).distinct().order_by("phase", "order")
    else:
        messages.error(request, "You don't have permission to manage chapter templates.")
        return redirect("dashboard:home")

    return render(request, "chapters/manage_templates.html", {
        "templates": templates,
        "is_admin":  is_admin,
    })


@login_required
@approved_required
def edit_chapter_template(request, pk):
    template = get_object_or_404(ChapterTemplate, pk=pk)
    user     = request.user

    can_edit = (
        user.is_admin_role or user.is_superuser or
        (template.department and template.department.head_id == user.pk)
    )
    if not can_edit:
        messages.error(request, "You don't have permission to edit this template.")
        return redirect("chapters:manage_templates")

    form = ChapterTemplateForm(request.POST or None, instance=template)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Chapter template '{template.title}' updated.")
        return redirect("chapters:manage_templates")

    return render(request, "chapters/edit_template.html", {
        "form":     form,
        "template": template,
    })


@login_required
@role_required("admin")
def create_chapter_template(request):
    form = ChapterTemplateCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        template            = form.save(commit=False)
        template.created_by = request.user
        template.save()
        messages.success(request, f"Chapter template '{template.title}' created.")
        return redirect("chapters:manage_templates")

    return render(request, "chapters/edit_template.html", {
        "form":     form,
        "template": None,
    })


# ---------------------------------------------------------------------------
# Admin — All Packages Overview
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def admin_package_list(request):
    packages = DocumentPackage.objects.select_related(
        "student", "proposal", "advisor_approved_by"
    ).order_by("-submitted_at")

    status_filter = request.GET.get("status")
    type_filter   = request.GET.get("type")

    if status_filter:
        packages = packages.filter(status=status_filter)
    if type_filter:
        packages = packages.filter(package_type=type_filter)

    return render(request, "chapters/admin_package_list.html", {
        "packages":       packages,
        "status_choices": DocumentPackage.Status.choices,
        "type_choices":   DocumentPackage.PackageType.choices,
        "active_status":  status_filter,
        "active_type":    type_filter,
    })


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _is_dept_head(user):
    from repository.models import Department
    return Department.objects.filter(head=user).exists()
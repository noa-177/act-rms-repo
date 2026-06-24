"""
defense/views.py
Schedule and manage proposal and final thesis defenses.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction
from django.core.paginator import Paginator

from .models import ProposalDefense, FinalDefense, DefenseCorrection
from .forms import (
    ProposalDefenseScheduleForm, ProposalDefenseResultForm,
    FinalDefenseScheduleForm, FinalDefenseResultForm,
    DefenseCorrectionForm,
)
from accounts.decorators import role_required, approved_required
from accounts.models import ActivityLog
from notifications.utils import notify


# ---------------------------------------------------------------------------
# Proposal Defense
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def schedule_proposal_defense(request, proposal_pk):
    """Admin schedules a proposal defense."""
    from proposals.models import Proposal
    proposal = get_object_or_404(Proposal, pk=proposal_pk)

    # Check if already scheduled
    existing = ProposalDefense.objects.filter(proposal=proposal).first()
    form     = ProposalDefenseScheduleForm(
        request.POST or None,
        instance=existing,
    )

    if request.method == "POST" and form.is_valid():
        defense             = form.save(commit=False)
        defense.proposal    = proposal
        defense.scheduled_by = request.user
        defense.save()

        # Notify student
        notify(
            recipient         = proposal.student,
            notification_type = "defense_scheduled",
            title             = "Proposal Defense Scheduled",
            message           = (
                f"Your proposal defense has been scheduled.\n"
                f"Date: {defense.defense_date}\n"
                f"Time: {defense.defense_time}\n"
                f"Room: {defense.room}"
            ),
            link     = f"/defense/proposal/{defense.pk}/",
            priority = "high",
        )

        # Notify examiners
        for examiner in [defense.internal_examiner, defense.external_examiner]:
            if examiner:
                notify(
                    recipient         = examiner,
                    notification_type = "defense_scheduled",
                    title             = "Defense Assigned",
                    message           = (
                        f'You are assigned to the proposal defense of '
                        f'"{proposal.title}" by {proposal.student.get_full_name()}.\n'
                        f"Date: {defense.defense_date} at {defense.defense_time}\n"
                        f"Room: {defense.room}"
                    ),
                    link     = f"/defense/proposal/{defense.pk}/",
                    priority = "high",
                )

        _log(request.user, ActivityLog.ActionType.DEFENSE_SCHEDULED,
             request, object_id=defense.pk)
        messages.success(request, "Defense scheduled and participants notified.")
        return redirect("defense:proposal_defense_detail", pk=defense.pk)

    return render(request, "defense/schedule_proposal_defense.html", {
        "form":     form,
        "proposal": proposal,
        "existing": existing,
    })


@login_required
@approved_required
def proposal_defense_detail(request, pk):
    """View proposal defense details."""
    defense  = get_object_or_404(ProposalDefense, pk=pk)
    proposal = defense.proposal
    user     = request.user

    is_student  = user == proposal.student
    is_examiner = user in [defense.internal_examiner, defense.external_examiner]
    is_admin    = user.is_admin_role or user.is_superuser

    if not any([is_student, is_examiner, is_admin]):
        messages.error(request, "You do not have access to this defense.")
        return redirect("dashboard:home")

    return render(request, "defense/proposal_defense_detail.html", {
        "defense":     defense,
        "proposal":    proposal,
        "is_student":  is_student,
        "is_examiner": is_examiner,
        "is_admin":    is_admin,
    })


@login_required
@role_required("admin", "internal_examiner", "external_examiner")
def record_proposal_defense_result(request, pk):
    """Record the outcome of a proposal defense."""
    defense = get_object_or_404(ProposalDefense, pk=pk)
    form    = ProposalDefenseResultForm(request.POST or None, instance=defense)

    if request.method == "POST" and form.is_valid():
        defense              = form.save(commit=False)
        defense.completed_at = timezone.now()
        defense.save()

        # Update proposal status based on result
        proposal = defense.proposal
        if defense.result == ProposalDefense.Result.PASS:
            proposal.status = "approved"
            proposal.approved_at = timezone.now()
        elif defense.result == ProposalDefense.Result.FAIL:
            proposal.status = "rejected"
        else:
            proposal.status = "revision_required"
        proposal.save()

        # Notify student
        notify(
            recipient         = proposal.student,
            notification_type = "defense_result",
            title             = "Proposal Defense Result",
            message           = (
                f"Your proposal defense result: "
                f"{defense.get_result_display()}\n"
                f"Score: {defense.score}/100"
                if defense.score else
                f"Your proposal defense result: {defense.get_result_display()}"
            ),
            link     = f"/defense/proposal/{defense.pk}/",
            priority = "high",
        )

        _log(request.user, ActivityLog.ActionType.DEFENSE_COMPLETED,
             request, object_id=defense.pk)
        messages.success(request, "Defense result recorded successfully.")
        return redirect("defense:proposal_defense_detail", pk=defense.pk)

    return render(request, "defense/record_proposal_result.html", {
        "form":    form,
        "defense": defense,
    })


# ---------------------------------------------------------------------------
# Final Defense
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def schedule_final_defense(request, thesis_pk):
    """Admin schedules a final thesis defense."""
    from repository.models import Thesis
    thesis   = get_object_or_404(Thesis, pk=thesis_pk)
    existing = FinalDefense.objects.filter(thesis=thesis).first()
    form     = FinalDefenseScheduleForm(
        request.POST or None,
        instance=existing,
    )

    if request.method == "POST" and form.is_valid():
        defense             = form.save(commit=False)
        defense.thesis      = thesis
        defense.scheduled_by = request.user
        defense.save()

        # Notify student
        student = thesis.uploaded_by
        if student:
            notify(
                recipient         = student,
                notification_type = "defense_scheduled",
                title             = "Final Defense Scheduled",
                message           = (
                    f"Your final thesis defense has been scheduled.\n"
                    f"Date: {defense.defense_date}\n"
                    f"Time: {defense.defense_time}\n"
                    f"Room: {defense.room}"
                ),
                link     = f"/defense/final/{defense.pk}/",
                priority = "urgent",
            )

        # Notify examiners
        for examiner in [defense.internal_examiner, defense.external_examiner]:
            if examiner:
                notify(
                    recipient         = examiner,
                    notification_type = "defense_scheduled",
                    title             = "Final Defense Assignment",
                    message           = (
                        f'You are assigned to the final defense of '
                        f'"{thesis.title}".\n'
                        f"Date: {defense.defense_date} at {defense.defense_time}\n"
                        f"Room: {defense.room}"
                    ),
                    link     = f"/defense/final/{defense.pk}/",
                    priority = "high",
                )

        _log(request.user, ActivityLog.ActionType.DEFENSE_SCHEDULED,
             request, object_id=defense.pk)
        messages.success(request, "Final defense scheduled and participants notified.")
        return redirect("defense:final_defense_detail", pk=defense.pk)

    return render(request, "defense/schedule_final_defense.html", {
        "form":     form,
        "thesis":   thesis,
        "existing": existing,
    })


@login_required
@approved_required
def final_defense_detail(request, pk):
    """View final defense details."""
    defense = get_object_or_404(FinalDefense, pk=pk)
    thesis  = defense.thesis
    user    = request.user

    is_student  = user == thesis.uploaded_by
    is_examiner = user in [defense.internal_examiner, defense.external_examiner]
    is_admin    = user.is_admin_role or user.is_superuser

    correction = DefenseCorrection.objects.filter(
        final_defense=defense
    ).first()

    return render(request, "defense/final_defense_detail.html", {
        "defense":     defense,
        "thesis":      thesis,
        "correction":  correction,
        "is_student":  is_student,
        "is_examiner": is_examiner,
        "is_admin":    is_admin,
    })


@login_required
@role_required("admin", "internal_examiner", "external_examiner")
def record_final_defense_result(request, pk):
    """Record the outcome of a final thesis defense."""
    defense = get_object_or_404(FinalDefense, pk=pk)
    form    = FinalDefenseResultForm(request.POST or None, instance=defense)

    if request.method == "POST" and form.is_valid():
        defense              = form.save(commit=False)
        defense.completed_at = timezone.now()
        defense.save()

        student = defense.thesis.uploaded_by
        if student:
            notify(
                recipient         = student,
                notification_type = "defense_result",
                title             = "Final Defense Result",
                message           = (
                    f"Your final defense result: "
                    f"{defense.get_result_display()}\n"
                    + (f"Score: {defense.score}/100\n" if defense.score else "")
                    + (f"Grade: {defense.grade}" if defense.grade else "")
                ),
                link     = f"/defense/final/{defense.pk}/",
                priority = "urgent",
            )

        _log(request.user, ActivityLog.ActionType.DEFENSE_COMPLETED,
             request, object_id=defense.pk)
        messages.success(request, "Final defense result recorded.")
        return redirect("defense:final_defense_detail", pk=defense.pk)

    return render(request, "defense/record_final_result.html", {
        "form":    form,
        "defense": defense,
    })


@login_required
def submit_defense_correction(request, defense_pk):
    """Student submits corrected thesis after final defense."""
    defense = get_object_or_404(FinalDefense, pk=defense_pk)

    if request.user != defense.thesis.uploaded_by:
        messages.error(request, "Only the thesis author can submit corrections.")
        return redirect("defense:final_defense_detail", pk=defense_pk)

    if not defense.is_completed:
        messages.error(request, "Defense has not been completed yet.")
        return redirect("defense:final_defense_detail", pk=defense_pk)

    form = DefenseCorrectionForm(
        request.POST or None,
        request.FILES or None,
    )

    if request.method == "POST" and form.is_valid():
        correction              = form.save(commit=False)
        correction.final_defense = defense
        correction.submitted_by  = request.user
        correction.file_size     = form.cleaned_data["file"].size
        correction.save()

        defense.corrections_submitted = True
        defense.save(update_fields=["corrections_submitted"])

        # Notify examiners
        for examiner in [defense.internal_examiner, defense.external_examiner]:
            if examiner:
                notify(
                    recipient         = examiner,
                    notification_type = "proposal_submitted",
                    title             = "Corrected Thesis Submitted",
                    message           = (
                        f"{request.user.get_full_name()} has submitted "
                        f"corrected thesis for final review."
                    ),
                    link     = f"/defense/final/{defense.pk}/",
                    priority = "high",
                )

        messages.success(request, "Corrected thesis submitted. Examiners have been notified.")
        return redirect("defense:final_defense_detail", pk=defense_pk)

    return render(request, "defense/submit_correction.html", {
        "form":    form,
        "defense": defense,
    })


@login_required
@role_required("internal_examiner", "external_examiner", "admin")
def approve_correction(request, defense_pk):
    """Examiner approves submitted corrections."""
    defense    = get_object_or_404(FinalDefense, pk=defense_pk)
    correction = get_object_or_404(DefenseCorrection, final_defense=defense)
    user       = request.user
    notes      = request.POST.get("notes", "")

    if request.method == "POST":
        if user == defense.internal_examiner or user.is_admin_role:
            correction.internal_approved    = True
            correction.internal_approved_at = timezone.now()
            correction.internal_notes       = notes
            defense.internal_approved       = True

        if user == defense.external_examiner or user.is_admin_role:
            correction.external_approved    = True
            correction.external_approved_at = timezone.now()
            correction.external_notes       = notes
            defense.external_approved       = True

        correction.save()
        defense.save()

        # Check if both approved — auto publish
        if defense.check_final_approval():
            student = defense.thesis.uploaded_by
            if student:
                notify(
                    recipient         = student,
                    notification_type = "thesis_published",
                    title             = "Thesis Fully Approved & Published!",
                    message           = (
                        "Congratulations! Your thesis has been approved by "
                        "all examiners and published to the repository."
                    ),
                    link     = defense.thesis.get_absolute_url(),
                    priority = "urgent",
                )
            messages.success(
                request,
                "Both examiners approved. Thesis is now FINAL APPROVED and published!"
            )
        else:
            messages.success(request, "Approval recorded. Waiting for other examiner.")

        return redirect("defense:final_defense_detail", pk=defense_pk)

    return render(request, "defense/approve_correction.html", {
        "defense":    defense,
        "correction": correction,
    })


# ---------------------------------------------------------------------------
# Defense List
# ---------------------------------------------------------------------------

@login_required
@approved_required
def defense_list(request):
    """List all defenses — role aware."""
    user = request.user

    if user.is_admin_role or user.is_superuser:
        proposal_defenses = ProposalDefense.objects.select_related(
            "proposal__student", "proposal__department"
        ).order_by("-defense_date")
        final_defenses = FinalDefense.objects.select_related(
            "thesis", "thesis__department"
        ).order_by("-defense_date")
    elif user.is_examiner:
        proposal_defenses = ProposalDefense.objects.filter(
            models.Q(internal_examiner=user) |
            models.Q(external_examiner=user)
        ).select_related("proposal__student")
        final_defenses = FinalDefense.objects.filter(
            models.Q(internal_examiner=user) |
            models.Q(external_examiner=user)
        ).select_related("thesis")
    else:
        proposal_defenses = ProposalDefense.objects.filter(
            proposal__student=user
        ).select_related("proposal")
        final_defenses = FinalDefense.objects.filter(
            thesis__uploaded_by=user
        ).select_related("thesis")

    return render(request, "defense/defense_list.html", {
        "proposal_defenses": proposal_defenses,
        "final_defenses":    final_defenses,
    })


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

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


# Fix missing import
from django.db import models
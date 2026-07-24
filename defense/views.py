"""
defense/views.py
Defense scheduling (with gate checks), result recording,
weighted criteria scoring, and criterion management.

Gate checks:
  Phase 1 Defense  → approved Phase 1 DocumentPackage required
  Progress Defense → ProgressDefenseApproval from advisor required
  Final Defense    → approved Final DocumentPackage ≥ 7 days old required
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction

from .models import (
    ProposalDefense, FinalDefense, DefenseCorrection,
    DefenseCriterion, DefenseScore,
)
from .forms import (
    ScheduleProposalDefenseForm, ScheduleFinalDefenseForm,
    Phase1DefenseResultForm, ProgressDefenseResultForm, FinalDefenseResultForm,
    DefenseScoringForm, DefenseCriterionForm, DefenseCorrectionForm,
)
from accounts.decorators import role_required, approved_required
from notifications.utils import notify, notify_bulk


# ---------------------------------------------------------------------------
# Defense List
# ---------------------------------------------------------------------------

@login_required
@approved_required
def defense_list(request):
    user = request.user

    if user.is_admin_role or user.is_superuser:
        proposal_defenses = ProposalDefense.objects.select_related(
            "proposal__student", "internal_examiner", "external_examiner"
        ).order_by("-defense_date")
        final_defenses = FinalDefense.objects.select_related(
            "thesis__uploaded_by", "internal_examiner", "external_examiner"
        ).order_by("-defense_date")
    elif user.is_examiner:
        from django.db.models import Q
        proposal_defenses = ProposalDefense.objects.filter(
            Q(internal_examiner=user) | Q(external_examiner=user)
        ).select_related("proposal__student").order_by("-defense_date")
        final_defenses = FinalDefense.objects.filter(
            Q(internal_examiner=user) | Q(external_examiner=user)
        ).select_related("thesis__uploaded_by").order_by("-defense_date")
    elif user.is_advisor:
        proposal_defenses = ProposalDefense.objects.filter(
            proposal__advisor=user
        ).select_related("proposal__student").order_by("-defense_date")
        final_defenses = FinalDefense.objects.filter(
            thesis__adviser=user
        ).select_related("thesis__uploaded_by").order_by("-defense_date")
    else:
        proposal_defenses = ProposalDefense.objects.filter(
            proposal__student=user
        ).order_by("-defense_date")
        final_defenses = FinalDefense.objects.filter(
            thesis__uploaded_by=user
        ).order_by("-defense_date")

    return render(request, "defense/defense_list.html", {
        "proposal_defenses": proposal_defenses,
        "final_defenses":    final_defenses,
    })


# ---------------------------------------------------------------------------
# Admin — Schedule Proposal Defense (Phase 1 or Progress)
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def schedule_proposal_defense(request, proposal_pk):
    from proposals.models import Proposal
    from chapters.models import DocumentPackage, ProgressDefenseApproval

    proposal = get_object_or_404(Proposal, pk=proposal_pk)
    form     = ScheduleProposalDefenseForm(request.POST or None)

    # We'll validate gate conditions after the form is submitted
    # so the admin can see what type they're selecting first

    if request.method == "POST" and form.is_valid():
        defense_type = form.cleaned_data["defense_type"]

        # ── Gate check: Phase 1 Defense ────────────────────────────────────
        if defense_type == ProposalDefense.DefenseType.PHASE1:
            pkg = DocumentPackage.objects.filter(
                proposal=proposal, package_type="phase1",
                status__in=["advisor_approved", "defense_ready"],
            ).first()
            if not pkg:
                messages.error(
                    request,
                    "Cannot schedule Phase 1 Defense: the student does not yet have "
                    "an advisor-approved Phase 1 Document Package (Chapters 1–4). "
                    "The student must submit and the advisor must approve the package first."
                )
                return render(request, "defense/schedule_proposal_defense.html", {
                    "proposal": proposal, "form": form,
                })

        # ── Gate check: Progress Defense ───────────────────────────────────
        elif defense_type == ProposalDefense.DefenseType.PROGRESS:
            approval = ProgressDefenseApproval.objects.filter(proposal=proposal).first()
            if not approval:
                messages.error(
                    request,
                    "Cannot schedule Progress Defense: the assigned advisor has not yet "
                    "approved this student for Progress Defense. "
                    "The advisor must give approval via the proposal page first."
                )
                return render(request, "defense/schedule_proposal_defense.html", {
                    "proposal": proposal, "form": form,
                })
            pkg = None

        with transaction.atomic():
            defense = form.save(commit=False)
            defense.proposal        = proposal
            defense.scheduled_by    = request.user
            defense.document_package = pkg if defense_type == ProposalDefense.DefenseType.PHASE1 else None
            defense.save()

        # Notify all participants
        participants = [
            p for p in [
                proposal.student,
                defense.internal_examiner,
                defense.external_examiner,
                defense.chairperson,
            ] if p
        ]
        for participant in participants:
            notify(
                recipient=participant,
                notification_type="defense_scheduled",
                title=f"{defense.get_defense_type_display()} Scheduled",
                message=(
                    f"{defense.get_defense_type_display()} for '{proposal.title}' "
                    f"has been scheduled for {defense.defense_date.strftime('%B %d, %Y')} "
                    f"at {defense.defense_time.strftime('%H:%M')} in {defense.room}."
                ),
                link=f"/defense/{defense.pk}/",
                priority="high",
            )

        messages.success(
            request,
            f"{defense.get_defense_type_display()} scheduled for {defense.defense_date}. "
            "All participants have been notified."
        )
        return redirect("defense:defense_list")

    return render(request, "defense/schedule_proposal_defense.html", {
        "proposal": proposal,
        "form":     form,
    })


# ---------------------------------------------------------------------------
# Admin — Schedule Final Defense
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def schedule_final_defense(request, thesis_pk):
    from repository.models import Thesis
    from chapters.models import DocumentPackage

    thesis = get_object_or_404(Thesis, pk=thesis_pk)
    form   = ScheduleFinalDefenseForm(request.POST or None)

    # Find the student's final package
    final_pkg = DocumentPackage.objects.filter(
        student=thesis.uploaded_by,
        package_type="final",
        status__in=["advisor_approved", "defense_ready"],
    ).order_by("-advisor_approved_at").first()

    gate_error   = None
    days_remaining = None

    if not final_pkg:
        gate_error = (
            "Cannot schedule Final Defense: the student does not have an "
            "advisor-approved Final Document Package. "
            "All chapters must be submitted and the advisor must approve the package first."
        )
    elif not final_pkg.is_final_defense_ready:
        days_remaining = final_pkg.days_until_defense_eligible
        gate_error = (
            f"Cannot schedule Final Defense yet. The Final Document Package was approved "
            f"on {final_pkg.advisor_approved_at.strftime('%B %d, %Y')}. "
            f"Final Defense may only be scheduled from "
            f"{final_pkg.earliest_defense_date.strftime('%B %d, %Y')} onwards "
            f"({days_remaining} day(s) remaining)."
        )

    if request.method == "POST" and form.is_valid():
        if gate_error:
            messages.error(request, gate_error)
            return render(request, "defense/schedule_final_defense.html", {
                "thesis": thesis, "form": form, "final_pkg": final_pkg,
                "gate_error": gate_error, "days_remaining": days_remaining,
            })

        defense_date = form.cleaned_data["defense_date"]
        if defense_date < final_pkg.earliest_defense_date:
            messages.error(
                request,
                f"Defense date {defense_date.strftime('%B %d, %Y')} is too early. "
                f"Earliest allowed: {final_pkg.earliest_defense_date.strftime('%B %d, %Y')}."
            )
            return render(request, "defense/schedule_final_defense.html", {
                "thesis": thesis, "form": form, "final_pkg": final_pkg,
                "gate_error": None, "days_remaining": 0,
            })

        with transaction.atomic():
            defense = form.save(commit=False)
            defense.thesis           = thesis
            defense.document_package = final_pkg
            defense.scheduled_by     = request.user
            defense.save()

        participants = [
            p for p in [
                thesis.uploaded_by,
                defense.internal_examiner,
                defense.external_examiner,
                defense.chairperson,
            ] if p
        ]
        for participant in participants:
            notify(
                recipient=participant,
                notification_type="defense_scheduled",
                title="Final Defense Scheduled",
                message=(
                    f"Final Defense for '{thesis.title}' has been scheduled for "
                    f"{defense.defense_date.strftime('%B %d, %Y')} "
                    f"at {defense.defense_time.strftime('%H:%M')} in {defense.room}."
                ),
                link=f"/defense/final/{defense.pk}/",
                priority="high",
            )

        messages.success(
            request,
            f"Final Defense scheduled for {defense.defense_date}. All participants notified."
        )
        return redirect("defense:defense_list")

    return render(request, "defense/schedule_final_defense.html", {
        "thesis":          thesis,
        "form":            form,
        "final_pkg":       final_pkg,
        "gate_error":      gate_error,
        "days_remaining":  days_remaining,
    })


# ---------------------------------------------------------------------------
# Examiner — Record Phase 1 or Progress Defense Result
# ---------------------------------------------------------------------------

@login_required
@approved_required
def record_proposal_defense_result(request, pk):
    defense = get_object_or_404(ProposalDefense, pk=pk)
    user    = request.user

    can_record = (
        user == defense.internal_examiner or
        user == defense.external_examiner or
        user == defense.chairperson or
        user.is_admin_role or user.is_superuser
    )
    if not can_record:
        messages.error(request, "You are not assigned to this defense.")
        return redirect("defense:defense_list")

    if defense.is_phase1:
        form = Phase1DefenseResultForm(request.POST or None, instance=defense)
    else:
        form = ProgressDefenseResultForm(request.POST or None, instance=defense)

    if request.method == "POST" and form.is_valid():
        form.save()

        notify(
            recipient=defense.proposal.student,
            notification_type="defense_result",
            title=f"{defense.get_defense_type_display()} — Result Recorded",
            message=(
                f"Your {defense.get_defense_type_display()} result has been recorded. "
                + (
                    f"Result: {defense.get_result_display()}"
                    if defense.is_phase1 else
                    f"Examiner feedback has been added. Check your defense page for details."
                )
            ),
            link=f"/defense/{defense.pk}/",
            priority="high",
        )

        messages.success(request, "Defense result recorded and student notified.")
        return redirect("defense:defense_detail", pk=pk)

    return render(request, "defense/record_result.html", {
        "defense": defense,
        "form":    form,
    })


# ---------------------------------------------------------------------------
# Examiner — Record Final Defense Result
# ---------------------------------------------------------------------------

@login_required
@approved_required
def record_final_defense_result(request, pk):
    defense = get_object_or_404(FinalDefense, pk=pk)
    user    = request.user

    can_record = (
        user == defense.internal_examiner or
        user == defense.external_examiner or
        user == defense.chairperson or
        user.is_admin_role or user.is_superuser
    )
    if not can_record:
        messages.error(request, "You are not assigned to this defense.")
        return redirect("defense:defense_list")

    form = FinalDefenseResultForm(request.POST or None, instance=defense)

    if request.method == "POST" and form.is_valid():
        form.save()

        if defense.result == FinalDefense.Result.PASS:
            # Auto-publish thesis
            thesis = defense.thesis
            thesis.status = "approved"
            thesis.approved_at = timezone.now()
            thesis.save()
            notify(
                recipient=thesis.uploaded_by,
                notification_type="thesis_approved",
                title="🎉 Final Defense PASSED — Thesis Published!",
                message=(
                    f"Congratulations! Your thesis '{thesis.title}' "
                    "has been published to the repository."
                ),
                link=thesis.get_absolute_url(),
                priority="high",
            )
        else:
            notify(
                recipient=defense.thesis.uploaded_by,
                notification_type="defense_result",
                title=f"Final Defense — {defense.get_result_display()}",
                message=(
                    f"Your Final Defense result has been recorded: {defense.get_result_display()}. "
                    "Check your defense page for details."
                ),
                link=f"/defense/final/{defense.pk}/",
                priority="high",
            )

        messages.success(request, "Final defense result recorded.")
        return redirect("defense:final_defense_detail", pk=pk)

    return render(request, "defense/record_final_result.html", {
        "defense": defense,
        "form":    form,
    })


# ---------------------------------------------------------------------------
# Examiner — Score Defense (Phase 1 or Final) using Weighted Criteria
# ---------------------------------------------------------------------------

@login_required
@approved_required
def score_defense(request, pk, defense_type):
    """
    defense_type: 'proposal' (Phase 1) or 'final'
    Examiner enters one score per active criterion.
    Each score is saved as a DefenseScore with auto-calculated weighted_score.
    """
    if defense_type == "proposal":
        defense = get_object_or_404(ProposalDefense, pk=pk)
        is_phase1 = defense.is_phase1
        if not is_phase1:
            messages.error(request, "Progress defenses do not use criteria scoring.")
            return redirect("defense:defense_detail", pk=pk)
        can_score = (
            request.user == defense.internal_examiner or
            request.user == defense.external_examiner or
            request.user.is_admin_role or request.user.is_superuser
        )
        criteria_type = "phase1"
    else:
        defense = get_object_or_404(FinalDefense, pk=pk)
        can_score = (
            request.user == defense.internal_examiner or
            request.user == defense.external_examiner or
            request.user.is_admin_role or request.user.is_superuser
        )
        criteria_type = "final"

    if not can_score:
        messages.error(request, "You are not assigned to this defense.")
        return redirect("defense:defense_list")

    # Check if examiner already scored this defense
    if defense_type == "proposal":
        already_scored = DefenseScore.objects.filter(
            proposal_defense=defense, examiner=request.user
        ).exists()
    else:
        already_scored = DefenseScore.objects.filter(
            final_defense=defense, examiner=request.user
        ).exists()

    if already_scored and request.method == "GET":
        messages.info(request, "You have already submitted scores for this defense.")

    criteria = list(DefenseCriterion.for_defense_type(criteria_type))
    total_weight = sum(c.weight for c in criteria)

    form = DefenseScoringForm(request.POST or None, criteria=criteria)

    if request.method == "POST" and form.is_valid():
        if already_scored:
            # Update existing scores
            for criterion in criteria:
                score_obj = DefenseScore.objects.get(
                    **({
                        "proposal_defense": defense if defense_type == "proposal" else None,
                        "final_defense":    defense if defense_type == "final" else None,
                    }),
                    criterion=criterion, examiner=request.user,
                ) if defense_type == "proposal" else DefenseScore.objects.get(
                    final_defense=defense, criterion=criterion, examiner=request.user,
                )
                score_obj.score = form.cleaned_data[f"score_{criterion.pk}"]
                score_obj.notes = form.cleaned_data.get(f"notes_{criterion.pk}", "")
                score_obj.save()
            messages.success(request, "Scores updated.")
        else:
            with transaction.atomic():
                for criterion in criteria:
                    kwargs = {
                        "criterion": criterion,
                        "examiner":  request.user,
                        "score":     form.cleaned_data[f"score_{criterion.pk}"],
                        "notes":     form.cleaned_data.get(f"notes_{criterion.pk}", ""),
                    }
                    if defense_type == "proposal":
                        kwargs["proposal_defense"] = defense
                    else:
                        kwargs["final_defense"] = defense
                    DefenseScore.objects.create(**kwargs)
            messages.success(request, "Scores submitted successfully.")

        if defense_type == "proposal":
            return redirect("defense:defense_detail", pk=pk)
        else:
            return redirect("defense:final_defense_detail", pk=pk)

    # Load existing scores for pre-filling if updating
    existing_scores = {}
    if already_scored:
        qs = (
            DefenseScore.objects.filter(proposal_defense=defense, examiner=request.user)
            if defense_type == "proposal"
            else DefenseScore.objects.filter(final_defense=defense, examiner=request.user)
        )
        existing_scores = {s.criterion_id: s for s in qs}

    return render(request, "defense/score_defense.html", {
        "defense":        defense,
        "defense_type":   defense_type,
        "criteria":       criteria,
        "form":           form,
        "already_scored": already_scored,
        "existing_scores": existing_scores,
        "total_weight":   total_weight,
    })


# ---------------------------------------------------------------------------
# Defense Detail Pages
# ---------------------------------------------------------------------------

@login_required
@approved_required
def defense_detail(request, pk):
    defense = get_object_or_404(ProposalDefense, pk=pk)
    user    = request.user

    is_examiner = (user == defense.internal_examiner or user == defense.external_examiner)
    is_student  = (user == defense.proposal.student)
    is_admin    = user.is_admin_role or user.is_superuser

    scores = defense.defense_scores.select_related("criterion", "examiner").order_by(
        "examiner", "criterion__order"
    )

    # Group scores by examiner
    scores_by_examiner = {}
    for score in scores:
        examiner_name = score.examiner.get_full_name()
        if examiner_name not in scores_by_examiner:
            scores_by_examiner[examiner_name] = {"scores": [], "total": 0}
        scores_by_examiner[examiner_name]["scores"].append(score)
        scores_by_examiner[examiner_name]["total"] += score.weighted_score

    return render(request, "defense/defense_detail.html", {
        "defense":             defense,
        "is_examiner":         is_examiner,
        "is_student":          is_student,
        "is_admin":            is_admin,
        "scores_by_examiner":  scores_by_examiner,
        "average_total":       defense.total_weighted_score,
    })


@login_required
@approved_required
def final_defense_detail(request, pk):
    defense = get_object_or_404(FinalDefense, pk=pk)
    user    = request.user

    is_examiner = (user == defense.internal_examiner or user == defense.external_examiner)
    is_student  = (user == defense.thesis.uploaded_by)
    is_admin    = user.is_admin_role or user.is_superuser

    correction = getattr(defense, "correction", None)

    scores = defense.defense_scores.select_related("criterion", "examiner").order_by(
        "examiner", "criterion__order"
    )
    scores_by_examiner = {}
    for score in scores:
        examiner_name = score.examiner.get_full_name()
        if examiner_name not in scores_by_examiner:
            scores_by_examiner[examiner_name] = {"scores": [], "total": 0}
        scores_by_examiner[examiner_name]["scores"].append(score)
        scores_by_examiner[examiner_name]["total"] += score.weighted_score

    return render(request, "defense/final_defense_detail.html", {
        "defense":            defense,
        "is_examiner":        is_examiner,
        "is_student":         is_student,
        "is_admin":           is_admin,
        "correction":         correction,
        "scores_by_examiner": scores_by_examiner,
        "average_total":      defense.total_weighted_score,
    })


# ---------------------------------------------------------------------------
# Admin — Manage Defense Criteria
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def manage_criteria(request):
    criteria = DefenseCriterion.objects.all().order_by("applies_to", "order")

    # Compute weight totals per type for validation display
    from django.db.models import Sum
    weight_totals = {
        "phase1": DefenseCriterion.objects.filter(is_active=True, applies_to__in=["phase1", "all"]).aggregate(t=Sum("weight"))["t"] or 0,
        "final":  DefenseCriterion.objects.filter(is_active=True, applies_to__in=["final",  "all"]).aggregate(t=Sum("weight"))["t"] or 0,
    }

    return render(request, "defense/manage_criteria.html", {
        "criteria":      criteria,
        "weight_totals": weight_totals,
    })


@login_required
@role_required("admin")
def edit_criterion(request, pk=None):
    criterion = get_object_or_404(DefenseCriterion, pk=pk) if pk else None
    form = DefenseCriterionForm(request.POST or None, instance=criterion)

    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        if not criterion:
            saved.created_by = request.user
        saved.save()
        action = "updated" if criterion else "created"
        messages.success(request, f"Criterion '{saved.name}' {action}.")
        return redirect("defense:manage_criteria")

    return render(request, "defense/edit_criterion.html", {
        "form":      form,
        "criterion": criterion,
    })


# ---------------------------------------------------------------------------
# Defense Corrections (existing logic preserved)
# ---------------------------------------------------------------------------

@login_required
@role_required("student")
def submit_defense_correction(request, pk):
    defense = get_object_or_404(FinalDefense, pk=pk, thesis__uploaded_by=request.user)
    existing = getattr(defense, "correction", None)

    form = DefenseCorrectionForm(request.POST or None, request.FILES or None, instance=existing)

    if request.method == "POST" and form.is_valid():
        correction = form.save(commit=False)
        correction.final_defense = defense
        correction.save()

        # Notify both examiners
        for examiner in [defense.internal_examiner, defense.external_examiner]:
            if examiner:
                notify(
                    recipient=examiner,
                    notification_type="defense_correction",
                    title="Correction Submitted — Approval Required",
                    message=(
                        f"{request.user.get_full_name()} submitted corrections for "
                        f"'{defense.thesis.title}'. Please review and approve."
                    ),
                    link=f"/defense/final/{defense.pk}/",
                    priority="high",
                )

        messages.success(request, "Corrections submitted. Both examiners have been notified.")
        return redirect("defense:final_defense_detail", pk=pk)

    return render(request, "defense/submit_correction.html", {
        "defense": defense,
        "form":    form,
    })


@login_required
@approved_required
def approve_defense_correction(request, pk):
    defense    = get_object_or_404(FinalDefense, pk=pk)
    correction = get_object_or_404(DefenseCorrection, final_defense=defense)
    user       = request.user

    if user == defense.internal_examiner:
        correction.internal_approved = True
        correction.internal_notes    = request.POST.get("notes", "")
    elif user == defense.external_examiner:
        correction.external_approved = True
        correction.external_notes    = request.POST.get("notes", "")
    else:
        messages.error(request, "You are not assigned to this defense.")
        return redirect("defense:final_defense_detail", pk=pk)

    correction.save()

    if correction.both_approved:
        defense.thesis.status = "approved"
        defense.thesis.approved_at = timezone.now()
        defense.thesis.save()
        notify(
            recipient=defense.thesis.uploaded_by,
            notification_type="thesis_approved",
            title="🎉 Thesis Published to Repository!",
            message=(
                f"Both examiners approved your corrections. "
                f"Your thesis '{defense.thesis.title}' is now published."
            ),
            link=defense.thesis.get_absolute_url(),
            priority="high",
        )
        messages.success(request, "Correction approved. Thesis auto-published!")
    else:
        messages.success(request, "Your approval recorded. Waiting for the other examiner.")

    return redirect("defense:final_defense_detail", pk=pk)
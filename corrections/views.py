"""
corrections/views.py
Student response + reviewer verification on individual correction items.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from .models import CorrectionItem
from proposals.models import Proposal
from notifications.utils import notify


@login_required
def correction_list(request, proposal_pk):
    """All correction items for a proposal, grouped by status."""
    proposal = get_object_or_404(Proposal, pk=proposal_pk)
    user = request.user

    is_student  = user == proposal.student
    is_advisor  = user == proposal.advisor
    is_examiner = proposal.examiner_assignments.filter(examiner=user, is_active=True).exists()
    is_admin    = user.is_admin_role or user.is_superuser

    if not any([is_student, is_advisor, is_examiner, is_admin]):
        messages.error(request, "You do not have access to these correction items.")
        return redirect("proposals:detail", pk=proposal_pk)

    items = proposal.correction_items.select_related(
        "raised_by", "verified_by",
        "proposal_review__examiner", "advisor_review__advisor",
    ).prefetch_related("history__changed_by").order_by("order", "created_at")

    return render(request, "corrections/list.html", {
        "proposal":       proposal,
        "items":          items,
        "pending_count":  items.filter(status="pending").count(),
        "addressed_count": items.filter(status="addressed").count(),
        "verified_count": items.filter(status="verified").count(),
        "total":          items.count(),
        "is_student":     is_student,
        "is_reviewer":    is_advisor or is_examiner or is_admin,
    })


@login_required
def respond_to_item(request, item_pk):
    """Student submits a response explaining how an item was addressed."""
    item = get_object_or_404(CorrectionItem, pk=item_pk)

    if request.user != item.proposal.student:
        messages.error(request, "Only the proposal owner can respond to correction items.")
        return redirect("corrections:list", proposal_pk=item.proposal_id)

    if item.status == CorrectionItem.Status.VERIFIED:
        messages.info(request, "This item has already been verified.")
        return redirect("corrections:list", proposal_pk=item.proposal_id)

    if request.method == "POST":
        response_text = request.POST.get("student_response", "").strip()
        if not response_text:
            messages.error(request, "Please describe how you addressed this item.")
            return redirect("corrections:respond", item_pk=item.pk)

        item.mark_addressed(response_text, request.user)

        reviewer = item.raised_by
        if reviewer:
            notify(
                recipient=reviewer,
                notification_type=(
                    "advisor_comment" if item.raised_by_role == "advisor"
                    else "proposal_reviewed"
                ),
                title="Student Responded to Correction Item",
                message=(
                    f"{request.user.get_full_name()} responded to item #{item.order} "
                    f'on "{item.proposal.title}":\n\n{response_text}'
                ),
                link=f"/corrections/proposal/{item.proposal_id}/",
                priority="normal",
            )

        messages.success(request, "Response submitted. Awaiting verification.")
        return redirect("corrections:list", proposal_pk=item.proposal_id)

    return render(request, "corrections/respond.html", {"item": item})


@login_required
def verify_item(request, item_pk):
    """Advisor/examiner/admin verifies or reopens an addressed item."""
    item     = get_object_or_404(CorrectionItem, pk=item_pk)
    proposal = item.proposal
    user     = request.user

    is_advisor  = user == proposal.advisor
    is_examiner = proposal.examiner_assignments.filter(examiner=user, is_active=True).exists()
    is_admin    = user.is_admin_role or user.is_superuser

    if not (is_advisor or is_examiner or is_admin):
        messages.error(request, "You are not authorized to verify this item.")
        return redirect("corrections:list", proposal_pk=proposal.pk)

    if item.status != CorrectionItem.Status.ADDRESSED:
        messages.info(request, "This item is not yet awaiting verification.")
        return redirect("corrections:list", proposal_pk=proposal.pk)

    if request.method == "POST":
        decision = request.POST.get("decision")
        notes    = request.POST.get("verification_notes", "").strip()

        if decision == "verify":
            item.mark_verified(user, notes)
            messages.success(request, f"Item #{item.order} verified as resolved.")
            notify(
                recipient=proposal.student,
                notification_type="proposal_reviewed",
                title="Correction Item Verified",
                message=f"Item #{item.order} on your proposal has been verified as resolved.",
                link=f"/corrections/proposal/{proposal.pk}/",
            )
        elif decision == "reopen":
            item.reopen(user, notes)
            messages.warning(request, f"Item #{item.order} reopened — student notified.")
            notify(
                recipient=proposal.student,
                notification_type="advisor_comment",
                title="Correction Item Reopened",
                message=(
                    f"Item #{item.order} on your proposal was not fully addressed.\n\n"
                    f"Reviewer notes: {notes or 'See item for details.'}"
                ),
                link=f"/corrections/proposal/{proposal.pk}/",
                priority="high",
            )
        else:
            messages.error(request, "Invalid decision.")

        return redirect("corrections:list", proposal_pk=proposal.pk)

    return render(request, "corrections/verify.html", {"item": item})
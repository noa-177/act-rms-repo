"""
proposals/views.py
Proposal lifecycle views — topic-gated submission, advisor review,
examiner assignment, version history, comments, structured
correction-item creation, and the admin Advisor Workload Dashboard.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponseForbidden
from django.db import transaction
from django.core.paginator import Paginator

from .models import (
    Proposal, ProposalVersion,
    ProposalExaminerAssignment, ProposalReview,
    ProposalComment, AdvisorReview,
)
from .forms import (
    ProposalSubmitForm, ProposalFileForm,
    ExaminerAssignmentForm, ProposalReviewForm,
    VerifyCorrectionsForm, ProposalCommentForm,
)
from accounts.decorators import role_required, approved_required
from accounts.models import ActivityLog
from notifications.utils import notify, notify_bulk
from corrections.utils import create_items_from_text


# ---------------------------------------------------------------------------
# Student — Submit Proposal (GATED on an approved Research Topic)
# ---------------------------------------------------------------------------

@login_required
@approved_required
def submit_proposal(request):
    from topics.models import ResearchTopic

    topic_pk = request.GET.get("topic")
    topic = None

    if topic_pk:
        topic = get_object_or_404(
            ResearchTopic, pk=topic_pk, student=request.user, status="approved"
        )
        if topic.has_proposal:
            messages.info(request, "A proposal has already been submitted for this topic.")
            return redirect("proposals:detail", pk=topic.proposals.first().pk)
    else:
        eligible = ResearchTopic.objects.filter(
            student=request.user, status="approved", proposals__isnull=True
        )
        if eligible.count() == 1:
            topic = eligible.first()
        elif eligible.count() > 1:
            messages.info(request, "You have multiple approved topics — choose one to proceed.")
            return render(request, "proposals/select_topic.html", {"topics": eligible})

    if not topic:
        messages.warning(
            request,
            "You need an APPROVED research topic before submitting a full proposal."
        )
        return redirect("topics:list")

    detail_form = ProposalSubmitForm(request.POST or None)
    file_form   = ProposalFileForm(
        request.POST or None, request.FILES or None, is_revision=False
    )

    if request.method == "POST":
        if detail_form.is_valid() and file_form.is_valid():
            with transaction.atomic():
                proposal               = detail_form.save(commit=False)
                proposal.student       = request.user
                proposal.topic         = topic
                proposal.title         = topic.title
                proposal.research_area = topic.research_area
                proposal.department    = topic.department
                proposal.status        = Proposal.Status.SUBMITTED_TO_ADVISOR
                proposal.submitted_at  = timezone.now()
                proposal.save()

                uploaded_file           = file_form.cleaned_data["file"]
                version                 = ProposalVersion()
                version.proposal        = proposal
                version.version_number  = 1
                version.submitted_by    = request.user
                version.file_size       = uploaded_file.size
                version.file_type       = uploaded_file.name.rsplit(".", 1)[-1].lower()
                version.is_current      = True
                version.change_summary  = file_form.cleaned_data.get("change_summary", "")
                version.file            = uploaded_file
                version.save()

                from .workload import auto_assign_advisor
                advisor = auto_assign_advisor(proposal)

            try:
                from plagiarism.tasks import run_proposal_plagiarism_check
                run_proposal_plagiarism_check(proposal.pk)
            except Exception:
                pass

            _log(request.user, ActivityLog.ActionType.PROPOSAL_SUBMIT,
                 request, object_id=proposal.pk, object_repr=proposal.title)

            if advisor:
                notify(
                    recipient=advisor,
                    notification_type="proposal_assigned",
                    title="New Proposal Assigned for Review",
                    message=(
                        f"{request.user.get_full_name()} submitted a proposal: "
                        f'"{proposal.title}". A plagiarism check has been completed.'
                    ),
                    link=proposal.get_absolute_url(),
                    priority="high",
                )
                messages.success(
                    request,
                    f"Proposal submitted! Automatically assigned to "
                    f"{advisor.get_full_name()} for advisor review."
                )
            else:
                messages.warning(
                    request,
                    "Proposal submitted, but no advisor is currently available "
                    "in your department. An administrator will assign one manually."
                )

            return redirect("proposals:detail", pk=proposal.pk)
        else:
            if not detail_form.is_valid():
                messages.error(request, "Please fix the errors in the proposal details.")
            if not file_form.is_valid():
                messages.error(request, "Please fix the errors in the file upload section.")

    return render(request, "proposals/submit.html", {
        "detail_form": detail_form,
        "file_form":   file_form,
        "topic":       topic,
    })


# ---------------------------------------------------------------------------
# Advisor — Gatekeeper Review
# ---------------------------------------------------------------------------

@login_required
@role_required("advisor")
def advisor_review_proposal(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk, advisor=request.user)

    if not proposal.is_with_advisor:
        messages.info(request, "This proposal is no longer awaiting your review.")
        return redirect("proposals:detail", pk=pk)

    plagiarism_report = proposal.proposal_plagiarism_report
    version = proposal.current_version

    if request.method == "POST":
        decision = request.POST.get("decision")
        comments = request.POST.get("comments", "").strip()
        ack      = request.POST.get("plagiarism_acknowledged") == "on"

        if decision not in ["approved", "revision_required"]:
            messages.error(request, "Please select a decision.")
            return redirect("proposals:advisor_review", pk=pk)

        with transaction.atomic():
            advisor_review = AdvisorReview.objects.create(
                proposal=proposal, advisor=request.user, version=version,
                decision=decision, comments=comments, plagiarism_acknowledged=ack,
            )
            proposal.status = (
                Proposal.Status.ADVISOR_APPROVED if decision == "approved"
                else Proposal.Status.ADVISOR_REVISION_REQUIRED
            )
            proposal.save()

            if decision == "revision_required" and comments:
                create_items_from_text(
                    proposal=proposal,
                    text=comments,
                    raised_by=request.user,
                    raised_by_role="advisor",
                    advisor_review=advisor_review,
                )

        if decision == "approved":
            notify(
                recipient=proposal.student,
                notification_type="advisor_clearance",
                title="Advisor Approved Your Proposal",
                message=(
                    f"{request.user.get_full_name()} approved your proposal "
                    f'"{proposal.title}". It has been forwarded to examiners.'
                ),
                link=proposal.get_absolute_url(), priority="high",
            )
            from accounts.models import User
            admins = User.objects.filter(role="admin", is_active=True)
            notify_bulk(
                recipients=admins, notification_type="proposal_assigned",
                title="Proposal Ready for Examiner Assignment",
                message=f'"{proposal.title}" was approved by advisor — assign examiners.',
                link=proposal.get_absolute_url(),
            )
            messages.success(request, "Proposal approved and forwarded to examiners.")
        else:
            notify(
                recipient=proposal.student,
                notification_type="advisor_comment",
                title="Advisor Requested Revisions",
                message=f"{request.user.get_full_name()} left feedback:\n\n{comments}",
                link=proposal.get_absolute_url(), priority="high",
            )
            messages.warning(
                request,
                "Revision request sent to student. Individual correction items "
                "have been created for tracking."
            )

        return redirect("proposals:detail", pk=pk)

    return render(request, "proposals/advisor_review.html", {
        "proposal": proposal, "version": version,
        "plagiarism_report": plagiarism_report,
    })


# ---------------------------------------------------------------------------
# Admin — Manually Reassign Advisor
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def reassign_advisor(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk)

    if request.method == "POST":
        from accounts.models import User
        new_advisor_id = request.POST.get("advisor")
        try:
            new_advisor = User.objects.get(pk=new_advisor_id, role="advisor")
            old_advisor = proposal.advisor
            proposal.advisor = new_advisor
            proposal.save(update_fields=["advisor"])

            notify(
                recipient=new_advisor, notification_type="advisor_assigned",
                title="Proposal Reassigned to You",
                message=f'Admin reassigned "{proposal.title}" to you for review.',
                link=proposal.get_absolute_url(), priority="high",
            )
            messages.success(
                request,
                f"Advisor reassigned from {old_advisor or 'none'} to {new_advisor.get_full_name()}."
            )
        except User.DoesNotExist:
            messages.error(request, "Invalid advisor selected.")

        return redirect("proposals:detail", pk=pk)

    from accounts.models import User
    advisors = User.objects.filter(
        role="advisor", department=proposal.department, is_active=True
    )
    from .workload import get_advisor_workload
    advisor_data = [get_advisor_workload(a) for a in advisors]

    return render(request, "proposals/reassign_advisor.html", {
        "proposal": proposal, "advisor_data": advisor_data,
    })


# ---------------------------------------------------------------------------
# Admin — Advisor Workload Dashboard (Group 6)
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def advisor_workload_dashboard(request):
    """
    Admin-only oversight page showing every department's advisors and
    their current workload, so the admin can spot overload before it
    happens and intervene manually (unavailability, reassignment, etc.)
    even though assignment itself is automatic.
    """
    from .workload import get_all_departments_workloads, MAX_RECOMMENDED_LOAD

    dept_data = get_all_departments_workloads()

    total_advisors   = sum(d["advisor_count"] for d in dept_data)
    total_active     = sum(d["total_active"] for d in dept_data)
    total_completed  = sum(d["total_completed"] for d in dept_data)
    total_overloaded = sum(d["overloaded_count"] for d in dept_data)

    return render(request, "proposals/workload_dashboard.html", {
        "dept_data":        dept_data,
        "total_advisors":   total_advisors,
        "total_active":     total_active,
        "total_completed":  total_completed,
        "total_overloaded": total_overloaded,
        "max_recommended":  MAX_RECOMMENDED_LOAD,
    })


# ---------------------------------------------------------------------------
# Proposal Detail
# ---------------------------------------------------------------------------

@login_required
@approved_required
def proposal_detail(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk)
    user = request.user

    is_student   = user == proposal.student
    is_examiner  = proposal.examiner_assignments.filter(examiner=user, is_active=True).exists()
    is_advisor   = user == proposal.advisor
    is_admin     = user.is_admin_role or user.is_superuser

    if not any([is_student, is_examiner, is_advisor, is_admin]):
        return HttpResponseForbidden("You do not have access to this proposal.")

    versions        = proposal.versions.order_by("-version_number")
    reviews         = proposal.reviews.select_related("examiner", "version")
    advisor_reviews = proposal.advisor_reviews.select_related("advisor")
    comments        = proposal.comments.filter(parent=None).select_related("author").prefetch_related("replies__author")

    if not (is_examiner or is_admin):
        comments = comments.filter(is_private=False)

    comment_form = ProposalCommentForm(user=user)
    assignments  = proposal.examiner_assignments.select_related("examiner")

    my_assignment = None
    if is_examiner:
        my_assignment = proposal.examiner_assignments.filter(examiner=user, is_active=True).first()

    correction_items = proposal.correction_items.all()
    correction_summary = {
        "total":     correction_items.count(),
        "pending":   correction_items.filter(status="pending").count(),
        "addressed": correction_items.filter(status="addressed").count(),
        "verified":  correction_items.filter(status="verified").count(),
    }

    if request.method == "POST" and "post_comment" in request.POST:
        comment_form = ProposalCommentForm(user=user, data=request.POST)
        if comment_form.is_valid():
            comment          = comment_form.save(commit=False)
            comment.proposal = proposal
            comment.author   = user
            parent_id = request.POST.get("parent_id")
            if parent_id:
                comment.parent = ProposalComment.objects.get(pk=parent_id)
            comment.save()

            if not is_student:
                notify(
                    recipient=proposal.student, notification_type="advisor_comment",
                    title="New Comment on Your Proposal",
                    message=f'{user.get_full_name()} commented on your proposal: "{proposal.title}"',
                    link=proposal.get_absolute_url(),
                )
            messages.success(request, "Comment posted.")
            return redirect("proposals:detail", pk=pk)

    return render(request, "proposals/detail.html", {
        "proposal": proposal, "versions": versions, "reviews": reviews,
        "advisor_reviews": advisor_reviews, "comments": comments,
        "comment_form": comment_form, "assignments": assignments,
        "my_assignment": my_assignment, "is_student": is_student,
        "is_examiner": is_examiner, "is_advisor": is_advisor, "is_admin": is_admin,
        "correction_summary": correction_summary,
    })


# ---------------------------------------------------------------------------
# Student — Resubmit Revised Version
# ---------------------------------------------------------------------------

@login_required
def resubmit_proposal(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk, student=request.user)

    if proposal.status not in [
        Proposal.Status.REVISION_REQUIRED,
        Proposal.Status.ADVISOR_REVISION_REQUIRED,
        Proposal.Status.DRAFT,
    ]:
        messages.error(request, "This proposal cannot be resubmitted at this stage.")
        return redirect("proposals:detail", pk=pk)

    file_form = ProposalFileForm(request.POST or None, request.FILES or None, is_revision=True)

    if request.method == "POST" and file_form.is_valid():
        was_advisor_stage = proposal.status == Proposal.Status.ADVISOR_REVISION_REQUIRED

        with transaction.atomic():
            new_version_number = proposal.latest_version_number + 1
            version                 = file_form.save(commit=False)
            version.proposal        = proposal
            version.version_number  = new_version_number
            version.submitted_by    = request.user
            version.file_size       = file_form.cleaned_data["file"].size
            version.file_type       = file_form.cleaned_data["file"].name.rsplit(".", 1)[-1].lower()
            version.is_current      = True
            version.save()

            if was_advisor_stage:
                proposal.status = Proposal.Status.SUBMITTED_TO_ADVISOR
            else:
                proposal.status = Proposal.Status.RESUBMITTED
                proposal.examiner_assignments.filter(is_active=True).update(
                    has_reviewed=False, decision="pending"
                )
            proposal.updated_at = timezone.now()
            proposal.save()

        if was_advisor_stage:
            try:
                from plagiarism.tasks import run_proposal_plagiarism_check
                run_proposal_plagiarism_check(proposal.pk)
            except Exception:
                pass
            if proposal.advisor:
                notify(
                    recipient=proposal.advisor, notification_type="proposal_submitted",
                    title="Revised Proposal Resubmitted",
                    message=f"{request.user.get_full_name()} resubmitted Version {new_version_number} of: \"{proposal.title}\"",
                    link=proposal.get_absolute_url(), priority="high",
                )
        else:
            examiners = [a.examiner for a in proposal.examiner_assignments.filter(is_active=True)]
            notify_bulk(
                recipients=examiners, notification_type="proposal_submitted",
                title="Revised Proposal Submitted",
                message=f"{request.user.get_full_name()} submitted Version {new_version_number} of: \"{proposal.title}\"",
                link=proposal.get_absolute_url(), priority="high",
            )

        messages.success(request, f"Version {new_version_number} submitted successfully!")
        return redirect("proposals:detail", pk=pk)

    return render(request, "proposals/resubmit.html", {"proposal": proposal, "file_form": file_form})


# ---------------------------------------------------------------------------
# Admin — Assign Examiners
# ---------------------------------------------------------------------------

@login_required
@role_required("admin")
def assign_examiners(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk)

    if proposal.status != Proposal.Status.ADVISOR_APPROVED:
        messages.error(
            request,
            f"Examiners can only be assigned after advisor approval. Current status: {proposal.get_status_display()}"
        )
        return redirect("proposals:detail", pk=proposal.pk)

    form = ExaminerAssignmentForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        examiners = form.cleaned_data["examiners"]
        deadline  = form.cleaned_data.get("deadline")

        with transaction.atomic():
            for examiner in examiners:
                assignment, created = ProposalExaminerAssignment.objects.get_or_create(
                    proposal=proposal, examiner=examiner,
                    defaults={"assigned_by": request.user, "deadline": deadline, "is_active": True}
                )
                if not created:
                    assignment.is_active = True
                    assignment.deadline = deadline
                    assignment.save()

                notify(
                    recipient=examiner, notification_type="proposal_assigned",
                    title="Proposal Assigned for Review",
                    message=(
                        f'You have been assigned to review: "{proposal.title}" '
                        f'by {proposal.student.get_full_name()}.'
                        + (f" Review deadline: {deadline}" if deadline else "")
                    ),
                    link=proposal.get_absolute_url(), priority="high",
                )

            proposal.status = Proposal.Status.UNDER_REVIEW
            proposal.save()

            notify(
                recipient=proposal.student, notification_type="proposal_reviewed",
                title="Examiners Assigned to Your Proposal",
                message=f"Your proposal \"{proposal.title}\" has been assigned to {examiners.count()} examiner(s).",
                link=proposal.get_absolute_url(),
            )

        _log(request.user, ActivityLog.ActionType.PROPOSAL_REVIEW, request, object_id=proposal.pk)
        messages.success(request, f"{examiners.count()} examiner(s) assigned and notified.")
        return redirect("proposals:detail", pk=pk)

    existing = proposal.examiner_assignments.select_related("examiner")
    return render(request, "proposals/assign_examiners.html", {
        "proposal": proposal, "form": form, "existing": existing,
    })


# ---------------------------------------------------------------------------
# Examiner — Submit Review
# ---------------------------------------------------------------------------

@login_required
@role_required("internal_examiner", "external_examiner")
def submit_review(request, pk):
    proposal   = get_object_or_404(Proposal, pk=pk)
    assignment = get_object_or_404(
        ProposalExaminerAssignment, proposal=proposal, examiner=request.user, is_active=True
    )
    version = proposal.current_version

    if not version:
        messages.error(request, "No proposal file found.")
        return redirect("proposals:detail", pk=pk)

    existing_review = ProposalReview.objects.filter(
        proposal=proposal, version=version, examiner=request.user
    ).first()
    if existing_review:
        messages.info(request, "You have already reviewed this version.")
        return redirect("proposals:detail", pk=pk)

    form = ProposalReviewForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            review = form.save(commit=False)
            review.proposal = proposal
            review.version = version
            review.examiner = request.user
            review.save()

            assignment.has_reviewed = True
            assignment.decision = form.cleaned_data["recommendation"]
            assignment.reviewed_at = timezone.now()
            assignment.save()

            rec = form.cleaned_data["recommendation"]
            if rec == ProposalReview.Recommendation.APPROVED:
                if proposal.all_examiners_reviewed:
                    all_approved = all(
                        a.decision == "approved"
                        for a in proposal.examiner_assignments.filter(is_active=True)
                    )
                    proposal.status = (
                        Proposal.Status.APPROVED if all_approved
                        else Proposal.Status.REVISION_REQUIRED
                    )
                    if proposal.status == Proposal.Status.APPROVED:
                        proposal.approved_at = timezone.now()
            else:
                proposal.status = Proposal.Status.REVISION_REQUIRED

            proposal.save()

            required_corrections = form.cleaned_data.get("required_corrections", "")
            if required_corrections:
                create_items_from_text(
                    proposal=proposal,
                    text=required_corrections,
                    raised_by=request.user,
                    raised_by_role="examiner",
                    proposal_review=review,
                )

        notify(
            recipient=proposal.student, notification_type="proposal_reviewed",
            title="Your Proposal Has Been Reviewed",
            message=f"{request.user.get_full_name()} reviewed: \"{proposal.title}\". Decision: {review.get_recommendation_display()}",
            link=proposal.get_absolute_url(), priority="high",
        )
        _log(request.user, ActivityLog.ActionType.PROPOSAL_REVIEW, request, object_id=proposal.pk)
        messages.success(request, "Review submitted successfully.")
        return redirect("proposals:detail", pk=pk)

    return render(request, "proposals/submit_review.html", {
        "proposal": proposal, "version": version, "form": form,
    })


# ---------------------------------------------------------------------------
# Examiner — Verify Corrections (free-text-level verification)
# ---------------------------------------------------------------------------

@login_required
@role_required("internal_examiner", "external_examiner", "admin")
def verify_corrections(request, review_pk):
    review = get_object_or_404(ProposalReview, pk=review_pk)
    proposal = review.proposal

    if request.method == "POST":
        verified = request.POST.get("corrections_verified") == "on"
        notes    = request.POST.get("verification_notes", "")

        review.corrections_verified = verified
        review.verification_notes = notes
        review.verified_at = timezone.now()
        review.save()

        if verified:
            all_verified = all(
                r.corrections_verified for r in proposal.reviews.filter(version=proposal.current_version)
            )
            if all_verified:
                proposal.status = Proposal.Status.APPROVED
                proposal.approved_at = timezone.now()
                proposal.save()

                notify(
                    recipient=proposal.student, notification_type="proposal_approved",
                    title="Proposal Fully Approved!",
                    message=f'Congratulations! Your proposal "{proposal.title}" has been approved.',
                    link=proposal.get_absolute_url(), priority="high",
                )

        messages.success(request, "Verification saved.")
        return redirect("proposals:detail", pk=proposal.pk)

    return render(request, "proposals/verify_corrections.html", {"review": review, "proposal": proposal})


# ---------------------------------------------------------------------------
# List Views
# ---------------------------------------------------------------------------

@login_required
@approved_required
def proposal_list(request):
    user = request.user

    if user.is_admin_role or user.is_superuser:
        proposals = Proposal.objects.all()
    elif user.is_examiner:
        proposal_ids = ProposalExaminerAssignment.objects.filter(
            examiner=user, is_active=True
        ).values_list("proposal_id", flat=True)
        proposals = Proposal.objects.filter(pk__in=proposal_ids)
    elif user.is_advisor:
        proposals = Proposal.objects.filter(advisor=user)
    else:
        proposals = Proposal.objects.filter(student=user)

    status_filter = request.GET.get("status")
    if status_filter:
        proposals = proposals.filter(status=status_filter)

    proposals = proposals.select_related("student", "department").order_by("-created_at")

    paginator = Paginator(proposals, 10)
    page_obj  = paginator.get_page(request.GET.get("page", 1))

    return render(request, "proposals/list.html", {
        "page_obj": page_obj, "status_choices": Proposal.Status.choices, "active_status": status_filter,
    })


@login_required
def version_history(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk)
    user = request.user

    is_student  = user == proposal.student
    is_examiner = proposal.examiner_assignments.filter(examiner=user).exists()
    is_advisor  = user == proposal.advisor
    is_admin    = user.is_admin_role or user.is_superuser

    if not any([is_student, is_examiner, is_advisor, is_admin]):
        return HttpResponseForbidden()

    versions = proposal.versions.order_by("-version_number")
    return render(request, "proposals/version_history.html", {"proposal": proposal, "versions": versions})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log(user, action, request, **kwargs):
    ip = (
        request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        or request.META.get("REMOTE_ADDR")
    )
    ActivityLog.objects.create(
        user=user, action=action, ip_address=ip,
        user_agent=request.META.get("HTTP_USER_AGENT", ""), **kwargs,
    )
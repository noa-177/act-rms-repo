"""
topics/views.py
Submit -> (similarity warning, confirm) -> Pending -> Department reviews
-> Approved/Rejected. Approved topics unlock full proposal submission.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone

from .models import ResearchTopic
from .forms import ResearchTopicForm
from .similarity import find_similar_topics
from accounts.decorators import role_required, approved_required
from notifications.utils import notify, notify_bulk


@login_required
@approved_required
def topic_list(request):
    """Role-aware: student sees own topics, reviewers see pending queue too."""
    user = request.user

    if user.is_admin_role or user.is_superuser:
        my_topics = ResearchTopic.objects.none()
        pending = ResearchTopic.objects.filter(status="pending").select_related("student", "department")
    elif getattr(user, "department", None) and user.department.head_id == user.id:
        my_topics = ResearchTopic.objects.none()
        pending = ResearchTopic.objects.filter(
            status="pending", department=user.department
        ).select_related("student", "department")
    else:
        my_topics = ResearchTopic.objects.filter(student=user).order_by("-submitted_at")
        pending = ResearchTopic.objects.none()

    return render(request, "topics/topic_list.html", {
        "my_topics": my_topics,
        "pending":   pending,
        "is_reviewer": pending.exists() or user.is_admin_role or user.is_superuser,
    })


@login_required
@role_required("student")
def submit_topic(request):
    """
    Two-step flow:
      1. Student fills form -> system checks similarity
      2. If similar topics found, show warning + "Submit Anyway" confirmation
      3. On confirm (or if no matches), save as PENDING and notify reviewer
    """
    user = request.user

    if not user.department:
        messages.error(request, "Your account has no department assigned. Contact an administrator.")
        return redirect("topics:list")

    active = ResearchTopic.objects.filter(
        student=user, status__in=["pending", "approved"]
    ).first()
    if active:
        messages.warning(
            request,
            f"You already have a topic with status '{active.get_status_display()}'. "
            "Wait for review or use that approved topic to submit a proposal."
        )
        return redirect("topics:detail", pk=active.pk)

    form = ResearchTopicForm(request.POST or None)
    similar_matches = []
    confirmed = request.POST.get("confirm_submit") == "1"

    if request.method == "POST" and form.is_valid():
        similar_matches = find_similar_topics(
            title=form.cleaned_data["title"],
            abstract=form.cleaned_data["abstract"],
            keywords=form.cleaned_data.get("keywords", ""),
        )

        if similar_matches and not confirmed:
            # Show warning page — don't save yet
            return render(request, "topics/topic_submit.html", {
                "form": form,
                "similar_matches": similar_matches,
                "show_warning": True,
                "post_data": request.POST,
            })

        topic            = form.save(commit=False)
        topic.student    = user
        topic.department = user.department
        topic.save()

        # Notify reviewer
        reviewer = topic.department.head if topic.department.head_id else None
        if reviewer:
            notify(
                recipient=reviewer,
                notification_type="proposal_submitted",
                title="New Research Topic Awaiting Review",
                message=f'{user.get_full_name()} submitted a research topic: "{topic.title}"',
                link=topic.get_absolute_url(),
                priority="normal",
            )
        else:
            from accounts.models import User
            admins = User.objects.filter(role="admin", is_active=True)
            notify_bulk(
                recipients=admins,
                notification_type="proposal_submitted",
                title="New Research Topic Awaiting Review (No Dept. Head Set)",
                message=f'{user.get_full_name()} submitted: "{topic.title}"',
                link=topic.get_absolute_url(),
            )

        messages.success(request, "Research topic submitted! Awaiting department review.")
        return redirect("topics:detail", pk=topic.pk)

    return render(request, "topics/topic_submit.html", {
        "form": form,
        "similar_matches": [],
        "show_warning": False,
    })


@login_required
@approved_required
def topic_detail(request, pk):
    topic = get_object_or_404(ResearchTopic, pk=pk)
    user  = request.user

    is_owner = user == topic.student
    can_review = topic.can_review(user)

    if not (is_owner or can_review):
        messages.error(request, "You don't have access to this topic.")
        return redirect("topics:list")

    return render(request, "topics/topic_detail.html", {
        "topic": topic,
        "is_owner": is_owner,
        "can_review": can_review,
    })


@login_required
@approved_required
def review_topic(request, pk):
    topic = get_object_or_404(ResearchTopic, pk=pk)
    user  = request.user

    if not topic.can_review(user):
        messages.error(request, "You are not authorized to review this topic.")
        return redirect("topics:detail", pk=pk)

    if topic.status != ResearchTopic.Status.PENDING:
        messages.info(request, "This topic has already been reviewed.")
        return redirect("topics:detail", pk=pk)

    similar_matches = find_similar_topics(
        title=topic.title, abstract=topic.abstract,
        keywords=topic.keywords, exclude_topic_pk=topic.pk,
    )

    if request.method == "POST":
        decision = request.POST.get("decision")
        notes    = request.POST.get("review_notes", "").strip()

        if decision not in ["approved", "rejected"]:
            messages.error(request, "Please select Approve or Reject.")
            return redirect("topics:review", pk=pk)

        topic.status       = decision
        topic.review_notes = notes
        topic.reviewed_by  = user
        topic.reviewed_at  = timezone.now()
        topic.save()

        if decision == "approved":
            notify(
                recipient=topic.student,
                notification_type="proposal_approved",
                title="Research Topic Approved!",
                message=(
                    f'Your research topic "{topic.title}" has been approved. '
                    f"You may now submit your full proposal."
                ),
                link=topic.get_absolute_url(),
                priority="high",
            )
            messages.success(request, "Topic approved. Student has been notified.")
        else:
            notify(
                recipient=topic.student,
                notification_type="proposal_revision",
                title="Research Topic Rejected",
                message=(
                    f'Your research topic "{topic.title}" was rejected.\n\n'
                    f"Reason: {notes or 'See your department for details.'}"
                ),
                link=topic.get_absolute_url(),
                priority="high",
            )
            messages.success(request, "Topic rejected. Student has been notified.")

        return redirect("topics:detail", pk=pk)

    return render(request, "topics/review_topic.html", {
        "topic": topic,
        "similar_matches": similar_matches,
    })
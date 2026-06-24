"""
deadlines/services.py
Logic for syncing submission rows, checking actual submission status
against each deadline type, and dispatching 7/3/1-day reminders.

NOTE: maps each deadline type to the relevant existing model/field.
If milestone type names change later, update PROGRESS_REPORT_MILESTONES below.
"""

from django.utils import timezone
from datetime import timedelta

from .models import Deadline, DeadlineSubmission

PROGRESS_REPORT_MILESTONES = ["progress_report_1", "progress_report_2"]


def get_department_students(department):
    from accounts.models import User
    return User.objects.filter(
        role="student", department=department, is_active=True, is_approved=True
    )


def sync_submissions_for_deadline(deadline: Deadline):
    """Ensure every current student in the department has a submission row."""
    students = get_department_students(deadline.department)
    for student in students:
        DeadlineSubmission.objects.get_or_create(
            deadline=deadline, student=student,
            defaults={"status": DeadlineSubmission.Status.PENDING},
        )


def check_student_fulfilled(deadline: Deadline, student) -> tuple[bool, "timezone.datetime|None"]:
    """
    Returns (fulfilled: bool, submitted_at: datetime|None) for whether
    the student has completed the action required by this deadline type.
    """
    dtype = deadline.deadline_type

    if dtype == Deadline.DeadlineType.PROPOSAL:
        from proposals.models import Proposal
        p = Proposal.objects.filter(
            student=student, submitted_at__isnull=False
        ).order_by("submitted_at").first()
        return (p is not None, p.submitted_at if p else None)

    if dtype == Deadline.DeadlineType.PROGRESS_REPORT:
        from progress.models import ResearchMilestone
        m = ResearchMilestone.objects.filter(
            student=student,
            milestone_type__in=PROGRESS_REPORT_MILESTONES,
            status__in=["submitted", "approved"],
            submitted_at__isnull=False,
        ).order_by("submitted_at").first()
        return (m is not None, m.submitted_at if m else None)

    if dtype == Deadline.DeadlineType.THESIS_SUBMISSION:
        from repository.models import Thesis
        t = Thesis.objects.filter(uploaded_by=student).order_by("created_at").first()
        return (t is not None, t.created_at if t else None)

    if dtype == Deadline.DeadlineType.DEFENSE_REGISTRATION:
        from defense.models import FinalDefense
        d = FinalDefense.objects.filter(
            thesis__uploaded_by=student
        ).order_by("scheduled_at").first()
        return (d is not None, d.scheduled_at if d else None)

    return (False, None)


def update_submission_statuses(deadline: Deadline):
    """
    Re-check every submission row for this deadline and update status:
      - already manually overridden by admin -> skip
      - fulfilled on/before effective due date -> ON_TIME
      - fulfilled after effective due date     -> LATE
      - not fulfilled and past effective date  -> MISSED
      - not fulfilled and still before date    -> PENDING
    """
    now = timezone.now()

    for sub in deadline.submissions.select_related("student"):
        if sub.admin_action != DeadlineSubmission.AdminAction.NONE:
            # Admin already made a manual decision — don't auto-override
            continue

        fulfilled, submitted_at = check_student_fulfilled(deadline, sub.student)
        effective_due = sub.effective_due_date

        if fulfilled:
            sub.submitted_at = submitted_at
            sub.status = (
                DeadlineSubmission.Status.ON_TIME
                if submitted_at <= effective_due
                else DeadlineSubmission.Status.LATE
            )
        else:
            sub.status = (
                DeadlineSubmission.Status.MISSED
                if now > effective_due
                else DeadlineSubmission.Status.PENDING
            )
        sub.save(update_fields=["submitted_at", "status", "updated_at"])


def send_deadline_reminders(deadline: Deadline):
    """Send 7 / 3 / 1 day reminder notifications, once each, per deadline."""
    from notifications.utils import notify_bulk

    if deadline.is_past_due or not deadline.is_active:
        return

    days = deadline.days_remaining
    students = [
        s.student for s in deadline.submissions.select_related("student")
        if s.status in [DeadlineSubmission.Status.PENDING]
    ]
    if not students:
        return

    def fire(flag_field, priority):
        if getattr(deadline, flag_field):
            return
        notify_bulk(
            recipients         = students,
            notification_type  = "deadline_reminder",
            title               = f"Reminder: {deadline.title}",
            message             = (
                f"'{deadline.title}' is due on "
                f"{deadline.due_date:%B %d, %Y at %H:%M}. "
                f"({deadline.days_remaining} day(s) remaining)"
            ),
            link                = "/deadlines/my/",
            priority            = priority,
        )
        setattr(deadline, flag_field, True)
        deadline.save(update_fields=[flag_field])

    if days == 7:
        fire("reminder_7_sent", "normal")
    elif days == 3:
        fire("reminder_3_sent", "high")
    elif days <= 1:
        fire("reminder_1_sent", "urgent")


def run_daily_deadline_check():
    """
    Entry point for the management command — call this once per day
    (via Windows Task Scheduler / cron, or manually for testing).
    """
    deadlines = Deadline.objects.filter(is_active=True)
    results = []
    for deadline in deadlines:
        sync_submissions_for_deadline(deadline)
        update_submission_statuses(deadline)
        send_deadline_reminders(deadline)
        results.append(deadline.title)
    return results
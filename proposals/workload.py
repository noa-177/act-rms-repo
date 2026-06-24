"""
proposals/workload.py
Fair, automatic advisor assignment based on current workload per department.
"""


def get_advisor_workload(advisor):
    """Return dict with workload stats for one advisor."""
    from .models import Proposal

    active_statuses = [
        "submitted_to_advisor", "advisor_revision_required",
        "advisor_approved", "under_review", "revision_required",
        "resubmitted", "approved",
    ]
    active_count = Proposal.objects.filter(
        advisor=advisor, status__in=active_statuses
    ).count()
    completed_count = Proposal.objects.filter(
        advisor=advisor, status="approved"
    ).count()

    return {
        "advisor": advisor,
        "active_projects": active_count,
        "completed_projects": completed_count,
        "total_assigned": active_count + completed_count,
    }


def get_department_workloads(department):
    """Return workload stats for every advisor in a department, sorted lightest-first."""
    from accounts.models import User

    advisors = User.objects.filter(
        role="advisor", department=department, is_active=True, is_approved=True
    )
    workloads = [get_advisor_workload(a) for a in advisors]
    workloads.sort(key=lambda w: w["active_projects"])
    return workloads


def auto_assign_advisor(proposal):
    """
    Automatically pick the advisor with the LIGHTEST active workload
    in the proposal's department. Returns the assigned User or None.
    """
    if not proposal.department:
        return None

    workloads = get_department_workloads(proposal.department)
    if not workloads:
        return None

    chosen = workloads[0]["advisor"]
    proposal.advisor = chosen
    proposal.save(update_fields=["advisor"])
    return chosen


MAX_RECOMMENDED_LOAD = 8


def is_overloaded(advisor):
    workload = get_advisor_workload(advisor)
    return workload["active_projects"] >= MAX_RECOMMENDED_LOAD
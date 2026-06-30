"""
proposals/workload.py
Fair, automatic advisor assignment based on current workload per department,
plus the data layer powering the Admin Advisor Workload Dashboard.
"""

MAX_RECOMMENDED_LOAD = 8   # soft cap — used for the "overloaded" warning badge


def get_advisor_workload(advisor):
    """Return dict with full workload stats for one advisor."""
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

    load_pct = (
        min(100, int((active_count / MAX_RECOMMENDED_LOAD) * 100))
        if MAX_RECOMMENDED_LOAD else 0
    )
    is_overloaded = active_count >= MAX_RECOMMENDED_LOAD

    if is_overloaded:
        status_label, status_color = "Overloaded", "danger"
    elif load_pct >= 50:
        status_label, status_color = "Near Capacity", "warning"
    else:
        status_label, status_color = "Available", "success"

    return {
        "advisor": advisor,
        "active_projects": active_count,
        "completed_projects": completed_count,
        "total_assigned": active_count + completed_count,
        "load_percentage": load_pct,
        "is_overloaded": is_overloaded,
        "status_label": status_label,
        "status_color": status_color,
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


def get_all_departments_workloads():
    """
    Return a list of dicts, one per department with at least one advisor,
    each containing the department, its advisor workloads, and summary
    stats. Powers the admin-facing Advisor Workload Dashboard.
    """
    from repository.models import Department

    results = []
    for dept in Department.objects.all().order_by("name"):
        workloads = get_department_workloads(dept)
        if not workloads:
            continue

        total_active = sum(w["active_projects"] for w in workloads)
        total_completed = sum(w["completed_projects"] for w in workloads)
        overloaded_count = sum(1 for w in workloads if w["is_overloaded"])
        avg_load = round(total_active / len(workloads), 1) if workloads else 0

        results.append({
            "department": dept,
            "workloads": workloads,
            "advisor_count": len(workloads),
            "total_active": total_active,
            "total_completed": total_completed,
            "overloaded_count": overloaded_count,
            "avg_load": avg_load,
        })
    return results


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


def is_overloaded(advisor):
    return get_advisor_workload(advisor)["is_overloaded"]
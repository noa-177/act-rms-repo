"""
dept_admin/views.py
Department Head and Dean administration pages.

Access control:
  Dean        → sees all departments, can view/manage both
  Dept Head   → scoped exclusively to their own department
  Admin       → has access to everything via the normal admin interface
"""

import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q

from .models import DepartmentSettings
from .forms import DepartmentSettingsForm, ChapterTemplateEditForm, CriterionEditForm
from accounts.decorators import approved_required
from accounts.models import User
from repository.models import Department, Thesis
from proposals.models import Proposal
from chapters.models import ChapterTemplate, DocumentPackage
from defense.models import ProposalDefense, FinalDefense, DefenseCriterion


# ---------------------------------------------------------------------------
# Access control helpers
# ---------------------------------------------------------------------------

def _get_dept_head_department(user):
    """Return the department a dept head manages (same as their own dept)."""
    if user.is_dept_head:
        return user.department
    return None


def _dept_head_required(view_func):
    """Decorator: only dept head and dean can access."""
    from functools import wraps
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        if not (request.user.is_dept_head or request.user.is_dean or
                request.user.is_admin_role or request.user.is_superuser):
            messages.error(request, "Access restricted to Department Heads and Dean only.")
            return redirect("dashboard:home")
        return view_func(request, *args, **kwargs)
    return wrapper


def _dean_required(view_func):
    """Decorator: only dean and admin can access."""
    from functools import wraps
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        if not (request.user.is_dean or request.user.is_admin_role or request.user.is_superuser):
            messages.error(request, "Access restricted to Dean only.")
            return redirect("dashboard:home")
        return view_func(request, *args, **kwargs)
    return wrapper


def _get_scoped_department(request, dept_code=None):
    """
    For dept heads: always returns their department.
    For dean/admin: returns dept by dept_code if provided, else None (all depts).
    """
    if request.user.is_dept_head:
        return request.user.department
    if dept_code:
        return Department.objects.filter(code=dept_code).first()
    return None


# ---------------------------------------------------------------------------
# Department Head Dashboard
# ---------------------------------------------------------------------------

@login_required
@approved_required
@_dept_head_required
def dept_head_dashboard(request):
    """
    Main dashboard for a Department Head.
    Scoped to their own department.
    """
    dept = _get_dept_head_department(request.user)
    if not dept:
        messages.error(request, "Your account is not linked to a department.")
        return redirect("dashboard:home")

    # Stats
    students = User.objects.filter(role="student", department=dept, is_active=True)
    advisors = User.objects.filter(role="advisor", department=dept, is_active=True)
    internal_examiners = User.objects.filter(role="internal_examiner", department=dept, is_active=True)
    external_examiners = User.objects.filter(role="external_examiner", department=dept, is_active=True)

    proposals = Proposal.objects.filter(department=dept)
    pending_proposals = proposals.filter(
        status__in=["submitted_to_advisor", "advisor_approved", "under_review"]
    )
    approved_proposals = proposals.filter(status="approved")

    theses = Thesis.objects.filter(department=dept)
    approved_theses = theses.filter(status="approved")
    pending_theses = theses.filter(status="pending")

    # Pending user approvals in this dept
    pending_users = User.objects.filter(
        department=dept, is_approved=False, is_active=True, is_email_verified=True
    )

    # Recent proposals
    recent_proposals = proposals.select_related("student").order_by("-created_at")[:8]

    # Upcoming defenses
    from django.utils import timezone
    upcoming_defenses = ProposalDefense.objects.filter(
        proposal__department=dept,
        defense_date__gte=timezone.now().date(),
    ).select_related("proposal__student").order_by("defense_date")[:5]

    # Settings
    dept_settings, _ = DepartmentSettings.objects.get_or_create(department=dept)

    return render(request, "dept_admin/dept_head_dashboard.html", {
        "dept":               dept,
        "dept_settings":      dept_settings,
        "student_count":      students.count(),
        "advisor_count":      advisors.count(),
        "int_examiner_count": internal_examiners.count(),
        "ext_examiner_count": external_examiners.count(),
        "pending_proposals":  pending_proposals.count(),
        "approved_proposals": approved_proposals.count(),
        "total_proposals":    proposals.count(),
        "approved_theses":    approved_theses.count(),
        "pending_theses":     pending_theses.count(),
        "pending_users":      pending_users,
        "recent_proposals":   recent_proposals,
        "upcoming_defenses":  upcoming_defenses,
    })


# ---------------------------------------------------------------------------
# Department Head — Manage Department Users
# ---------------------------------------------------------------------------

@login_required
@approved_required
@_dept_head_required
def dept_user_list(request):
    dept = _get_dept_head_department(request.user)
    role_filter = request.GET.get("role", "")
    status_filter = request.GET.get("status", "")

    users = User.objects.filter(department=dept).order_by("role", "first_name")

    if role_filter:
        users = users.filter(role=role_filter)
    if status_filter == "pending":
        users = users.filter(is_approved=False)
    elif status_filter == "active":
        users = users.filter(is_approved=True)

    return render(request, "dept_admin/user_list.html", {
        "dept":           dept,
        "users":          users,
        "role_choices":   User.Role.choices,
        "active_role":    role_filter,
        "active_status":  status_filter,
    })


@login_required
@approved_required
@_dept_head_required
def approve_dept_user(request, user_pk):
    dept = _get_dept_head_department(request.user)
    target = get_object_or_404(User, pk=user_pk, department=dept)

    if request.method == "POST":
        target.is_approved = not target.is_approved
        target.save(update_fields=["is_approved"])
        action = "approved" if target.is_approved else "suspended"
        messages.success(request, f"{target.get_full_name()} {action}.")

    return redirect("dept_admin:user_list")


# ---------------------------------------------------------------------------
# Department Head — Manage Chapter Templates
# ---------------------------------------------------------------------------

@login_required
@approved_required
@_dept_head_required
def manage_chapters(request):
    dept = _get_dept_head_department(request.user)
    templates = ChapterTemplate.objects.filter(
        Q(department=dept) | Q(department=None)
    ).order_by("phase", "order")

    return render(request, "dept_admin/manage_chapters.html", {
        "dept":      dept,
        "templates": templates,
    })


@login_required
@approved_required
@_dept_head_required
def edit_chapter(request, pk):
    dept = _get_dept_head_department(request.user)
    template = get_object_or_404(ChapterTemplate, pk=pk)

    # Dept head can only edit their dept's templates or global ones
    if template.department and template.department != dept:
        messages.error(request, "You can only edit templates for your department.")
        return redirect("dept_admin:manage_chapters")

    form = ChapterTemplateEditForm(request.POST or None, instance=template)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        if not saved.department:
            # Create a dept-specific override instead of modifying global
            saved.pk = None
            saved.department = dept
        saved.save()
        messages.success(request, f"Chapter '{saved.title}' updated for {dept.name}.")
        return redirect("dept_admin:manage_chapters")

    return render(request, "dept_admin/edit_chapter.html", {
        "dept":     dept,
        "form":     form,
        "template": template,
    })


# ---------------------------------------------------------------------------
# Department Head — Manage Evaluation Criteria
# ---------------------------------------------------------------------------

@login_required
@approved_required
@_dept_head_required
def manage_criteria(request):
    dept = _get_dept_head_department(request.user)
    criteria = DefenseCriterion.objects.filter(
        Q(department=dept) | Q(department=None)
    ).order_by("applies_to", "order")

    from django.db.models import Sum
    bsc_total = (
        DefenseCriterion.objects.filter(
            is_active=True, applies_to__in=["bsc", "all"]
        ).filter(Q(department=dept) | Q(department=None))
        .aggregate(t=Sum("weight"))["t"] or 0
    )
    msc_total = (
        DefenseCriterion.objects.filter(
            is_active=True, applies_to__in=["msc", "all"]
        ).filter(Q(department=dept) | Q(department=None))
        .aggregate(t=Sum("weight"))["t"] or 0
    )

    return render(request, "dept_admin/manage_criteria.html", {
        "dept":      dept,
        "criteria":  criteria,
        "bsc_total": bsc_total,
        "msc_total": msc_total,
    })


@login_required
@approved_required
@_dept_head_required
def edit_criterion(request, pk=None):
    dept = _get_dept_head_department(request.user)
    criterion = get_object_or_404(DefenseCriterion, pk=pk) if pk else None

    if criterion and criterion.department and criterion.department != dept:
        messages.error(request, "You can only edit criteria for your department.")
        return redirect("dept_admin:manage_criteria")

    form = CriterionEditForm(request.POST or None, instance=criterion)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.department = dept
        saved.created_by = request.user
        saved.save()
        action = "updated" if criterion else "created"
        messages.success(request, f"Criterion '{saved.name}' {action}.")
        return redirect("dept_admin:manage_criteria")

    return render(request, "dept_admin/edit_criterion.html", {
        "dept":      dept,
        "form":      form,
        "criterion": criterion,
    })


# ---------------------------------------------------------------------------
# Department Head — Manage Settings (weights, grading)
# ---------------------------------------------------------------------------

@login_required
@approved_required
@_dept_head_required
def manage_settings(request):
    dept = _get_dept_head_department(request.user)
    dept_settings, _ = DepartmentSettings.objects.get_or_create(department=dept)
    form = DepartmentSettingsForm(request.POST or None, instance=dept_settings)

    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.updated_by = request.user
        saved.save()
        messages.success(request, "Department settings updated successfully.")
        return redirect("dept_admin:settings")

    return render(request, "dept_admin/manage_settings.html", {
        "dept":         dept,
        "dept_settings": dept_settings,
        "form":         form,
    })


# ---------------------------------------------------------------------------
# Dean Dashboard
# ---------------------------------------------------------------------------

@login_required
@approved_required
@_dean_required
def dean_dashboard(request):
    """
    Dean's overview — sees both departments side by side.
    """
    departments = Department.objects.all().order_by("name")
    dept_data = []

    for dept in departments:
        students = User.objects.filter(role="student", department=dept, is_active=True)
        proposals = Proposal.objects.filter(department=dept)
        theses = Thesis.objects.filter(department=dept)
        dept_settings, _ = DepartmentSettings.objects.get_or_create(department=dept)

        dept_head = User.objects.filter(
            role="dept_head", department=dept, is_active=True
        ).first()

        dept_data.append({
            "dept":             dept,
            "dept_head":        dept_head,
            "dept_settings":    dept_settings,
            "student_count":    students.count(),
            "proposal_count":   proposals.count(),
            "approved_proposals": proposals.filter(status="approved").count(),
            "thesis_count":     theses.filter(status="approved").count(),
            "pending_users":    User.objects.filter(
                department=dept, is_approved=False, is_active=True
            ).count(),
        })

    total_students   = User.objects.filter(role="student", is_active=True).count()
    total_advisors   = User.objects.filter(role="advisor", is_active=True).count()
    total_proposals  = Proposal.objects.count()
    total_theses     = Thesis.objects.filter(status="approved").count()
    total_dept_heads = User.objects.filter(role="dept_head", is_active=True).count()

    # All dept heads for management
    dept_heads = User.objects.filter(role="dept_head", is_active=True).select_related("department")

    return render(request, "dept_admin/dean_dashboard.html", {
        "dept_data":       dept_data,
        "dept_heads":      dept_heads,
        "total_students":  total_students,
        "total_advisors":  total_advisors,
        "total_proposals": total_proposals,
        "total_theses":    total_theses,
        "total_dept_heads": total_dept_heads,
    })


# ---------------------------------------------------------------------------
# Dean — Manage Department Heads
# ---------------------------------------------------------------------------

@login_required
@approved_required
@_dean_required
def dean_manage_dept_heads(request):
    dept_heads = User.objects.filter(role="dept_head").select_related("department").order_by("department__name")
    all_users  = User.objects.filter(
        role__in=["advisor", "admin"], is_active=True
    ).select_related("department").order_by("first_name")

    return render(request, "dept_admin/dean_dept_heads.html", {
        "dept_heads": dept_heads,
        "all_users":  all_users,
        "departments": Department.objects.all(),
    })


@login_required
@approved_required
@_dean_required
def dean_assign_dept_head(request):
    """Dean assigns a user as department head."""
    if request.method == "POST":
        user_pk = request.POST.get("user_pk")
        dept_pk = request.POST.get("dept_pk")
        try:
            target = User.objects.get(pk=user_pk)
            dept   = Department.objects.get(pk=dept_pk)
            # Remove old dept head of this dept
            User.objects.filter(role="dept_head", department=dept).update(role="advisor")
            target.role       = "dept_head"
            target.department = dept
            target.is_approved = True
            target.save(update_fields=["role", "department", "is_approved"])
            messages.success(request, f"{target.get_full_name()} assigned as Department Head of {dept.name}.")
        except (User.DoesNotExist, Department.DoesNotExist):
            messages.error(request, "Invalid user or department.")

    return redirect("dept_admin:dean_dept_heads")
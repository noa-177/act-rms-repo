"""repository/context_processors.py"""

from .models import Thesis, Department


def global_stats(request):
    """Inject global stats + permission flags into every template context."""
    user_is_dept_head = False
    if request.user.is_authenticated:
        user_is_dept_head = Department.objects.filter(head=request.user).exists()

    return {
        "global_thesis_count": Thesis.objects.filter(status="approved").count(),
        "global_dept_count": Department.objects.count(),
        "user_is_dept_head": user_is_dept_head,
    }
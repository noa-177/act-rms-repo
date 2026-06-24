from .models import Thesis, Department


def global_stats(request):
    return {
        "global_thesis_count": Thesis.objects.filter(status="approved").count(),
        "global_dept_count": Department.objects.count(),
        "pending_count": Thesis.objects.filter(status="pending").count(),
    }
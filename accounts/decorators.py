from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("accounts:login")
            if request.user.role not in roles and not request.user.is_superuser:
                messages.error(request, "You do not have permission to access this page.")
                return redirect("dashboard:home")
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def approved_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("accounts:login")
        if not request.user.is_approved and not request.user.is_superuser:
            messages.warning(request, "Your account is pending approval.")
            return redirect("accounts:login")
        return view_func(request, *args, **kwargs)
    return wrapper
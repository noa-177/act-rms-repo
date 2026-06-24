from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin


class ActivityLogMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.user.is_authenticated:
            now = timezone.now()
            last_seen = request.user.last_seen
            if last_seen is None or (now - last_seen).seconds > 300:
                from accounts.models import User
                User.objects.filter(pk=request.user.pk).update(last_seen=now)
"""ACT-RMS — Root URL Configuration"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/",        admin.site.urls),
    path("",              RedirectView.as_view(pattern_name="dashboard:home"), name="root"),
    path("accounts/",     include("accounts.urls",      namespace="accounts")),
    path("repository/",   include("repository.urls",    namespace="repository")),
    path("plagiarism/",   include("plagiarism.urls",    namespace="plagiarism")),
    path("dashboard/",    include("dashboard.urls",     namespace="dashboard")),
    path("notifications/",include("notifications.urls", namespace="notifications")),
    path("proposals/",    include("proposals.urls",     namespace="proposals")),
    path("defense/",      include("defense.urls",       namespace="defense")),
    path("progress/",     include("progress.urls",      namespace="progress")),
    path("analytics/",    include("analytics.urls",     namespace="analytics")),
    path("deadlines/",    include("deadlines.urls",     namespace="deadlines")),
    path("topics/",       include("topics.urls",        namespace="topics")),
    path("corrections/",  include("corrections.urls",   namespace="corrections")),
    path("chapters/",     include("chapters.urls",      namespace="chapters")),
    path("dept/",         include("dept_admin.urls",    namespace="dept_admin")),  # NEW
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler403 = "accounts.views.error_403"
handler404 = "accounts.views.error_404"
handler500 = "accounts.views.error_500"
from django.urls import path
from . import views

app_name = "notifications"

urlpatterns = [
    path("",                        views.inbox,            name="inbox"),
    path("mark-read/<int:pk>/",     views.mark_read,        name="mark_read"),
    path("mark-all-read/",          views.mark_all_read,    name="mark_all_read"),
    path("unread-count/",           views.unread_count,     name="unread_count"),
    path("preferences/",            views.preferences,      name="preferences"),
]
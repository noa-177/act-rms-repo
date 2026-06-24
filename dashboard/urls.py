from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("",          views.home,               name="home"),
    path("activity/", views.activity_log_view,  name="activity_log"),
]
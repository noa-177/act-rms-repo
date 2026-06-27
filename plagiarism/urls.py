from django.urls import path
from . import views

app_name = "plagiarism"

urlpatterns = [
    path("reports/",                       views.report_list,       name="report_list"),
    path("reports/<int:report_pk>/",       views.report_detail,     name="report_detail"),
    path("recheck/thesis/<slug:slug>/",    views.recheck_thesis,    name="recheck"),
    path("recheck/proposal/<int:pk>/",     views.recheck_proposal,  name="recheck_proposal"),
]
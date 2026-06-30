from django.urls import path
from . import views

app_name = "proposals"

urlpatterns = [
    path("",                                views.proposal_list,             name="list"),
    path("submit/",                         views.submit_proposal,           name="submit"),
    path("workload/",                       views.advisor_workload_dashboard, name="workload_dashboard"),
    path("<int:pk>/",                       views.proposal_detail,           name="detail"),
    path("<int:pk>/resubmit/",              views.resubmit_proposal,         name="resubmit"),
    path("<int:pk>/advisor-review/",        views.advisor_review_proposal,   name="advisor_review"),
    path("<int:pk>/reassign-advisor/",      views.reassign_advisor,          name="reassign_advisor"),
    path("<int:pk>/assign-examiners/",      views.assign_examiners,          name="assign_examiners"),
    path("<int:pk>/review/",                views.submit_review,             name="submit_review"),
    path("<int:pk>/versions/",              views.version_history,           name="version_history"),
    path("review/<int:review_pk>/verify/",  views.verify_corrections,        name="verify_corrections"),
]
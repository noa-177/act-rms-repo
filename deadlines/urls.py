from django.urls import path
from . import views

app_name = "deadlines"

urlpatterns = [
    # Admin management
    path("",                              views.deadline_list,     name="list"),
    path("create/",                       views.deadline_create,   name="create"),
    path("<int:pk>/edit/",                views.deadline_edit,     name="edit"),
    path("<int:pk>/delete/",              views.deadline_delete,   name="delete"),
    path("<int:pk>/submissions/",         views.submission_list,   name="submission_list"),
    path("submission/<int:sub_pk>/action/", views.submission_action, name="submission_action"),

    # Student / general view
    path("my/",                           views.my_deadlines,      name="my_deadlines"),
]
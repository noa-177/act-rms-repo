from django.urls import path
from . import views

app_name = "progress"

urlpatterns = [
    path("",
         views.my_progress,
         name="my_progress"),

    path("students/",
         views.all_students_progress,
         name="all_students"),

    path("student/<int:student_pk>/",
         views.student_progress,
         name="student_progress"),

    path("milestone/<int:milestone_pk>/submit/",
         views.submit_milestone,
         name="submit_milestone"),

    path("milestone/<int:milestone_pk>/review/",
         views.review_milestone,
         name="review_milestone"),
]
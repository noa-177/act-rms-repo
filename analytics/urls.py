from django.urls import path
from . import views

app_name = "analytics"

urlpatterns = [
    path("",                    views.overview,             name="overview"),
    path("export/thesis/",      views.export_thesis_csv,    name="export_thesis"),
    path("export/users/",       views.export_users_csv,     name="export_users"),
    path("export/plagiarism/",  views.export_plagiarism_csv, name="export_plagiarism"),
]
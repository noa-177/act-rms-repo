from django.urls import path
from . import views

app_name = "repository"

urlpatterns = [
    path("", views.thesis_list, name="thesis_list"),
    path("upload/", views.thesis_upload, name="thesis_upload"),
    path("my-uploads/", views.my_uploads, name="my_uploads"),
    path("my-bookmarks/", views.my_bookmarks, name="my_bookmarks"),
    path("pending/", views.pending_queue, name="pending_queue"),
    path("<slug:slug>/", views.thesis_detail, name="thesis_detail"),
    path("<slug:slug>/edit/", views.thesis_edit, name="thesis_edit"),
    path("<slug:slug>/viewer/", views.thesis_viewer, name="thesis_viewer"),
    path("<slug:slug>/stream/", views.thesis_stream, name="thesis_stream"),
    path("<slug:slug>/approve/", views.approve_thesis, name="approve_thesis"),
    path("<slug:slug>/bookmark/", views.toggle_bookmark, name="toggle_bookmark"),
]
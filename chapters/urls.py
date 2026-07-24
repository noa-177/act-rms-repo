from django.urls import path
from . import views

app_name = "chapters"

urlpatterns = [
    path("",                                   views.chapter_overview,          name="overview"),
    path("proposal/<int:proposal_pk>/",        views.chapter_overview,          name="overview_for"),
    path("submit/<int:proposal_pk>/<str:package_type>/", views.submit_package,  name="submit_package"),
    path("package/<int:pk>/",                  views.package_detail,            name="package_detail"),
    path("package/<int:pk>/review/",           views.review_package,            name="review_package"),
    path("proposal/<int:proposal_pk>/progress-approval/", views.approve_for_progress_defense, name="progress_approval"),
    path("templates/",                         views.manage_chapter_templates,  name="manage_templates"),
    path("templates/<int:pk>/edit/",           views.edit_chapter_template,     name="edit_template"),
    path("templates/create/",                  views.create_chapter_template,   name="create_template"),
    path("admin/packages/",                    views.admin_package_list,        name="admin_package_list"),
]
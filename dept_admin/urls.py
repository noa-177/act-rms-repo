from django.urls import path
from . import views

app_name = "dept_admin"

urlpatterns = [
    # Department Head
    path("",                           views.dept_head_dashboard,   name="dashboard"),
    path("users/",                     views.dept_user_list,        name="user_list"),
    path("users/<int:user_pk>/approve/", views.approve_dept_user,  name="approve_user"),
    path("chapters/",                  views.manage_chapters,       name="manage_chapters"),
    path("chapters/<int:pk>/edit/",    views.edit_chapter,          name="edit_chapter"),
    path("criteria/",                  views.manage_criteria,       name="manage_criteria"),
    path("criteria/new/",              views.edit_criterion,        name="create_criterion"),
    path("criteria/<int:pk>/edit/",    views.edit_criterion,        name="edit_criterion"),
    path("settings/",                  views.manage_settings,       name="settings"),

    # Dean
    path("dean/",                      views.dean_dashboard,        name="dean_dashboard"),
    path("dean/dept-heads/",           views.dean_manage_dept_heads, name="dean_dept_heads"),
    path("dean/dept-heads/assign/",    views.dean_assign_dept_head, name="dean_assign"),
]
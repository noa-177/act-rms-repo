from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    # Auth
    path("login/",                       views.login_view,                name="login"),
    path("logout/",                      views.logout_view,               name="logout"),
    path("register/",                    views.register_view,             name="register"),
    path("registration-pending/",        views.registration_pending_view, name="registration_pending"),

    # Email verification
    path("verify-email/<str:token>/",    views.verify_email_view,         name="verify_email"),
    path("resend-verification/",         views.resend_verification_view,  name="resend_verification"),

    # Password reset
    path("forgot-password/",             views.forgot_password_view,      name="forgot_password"),
    path("reset-password/<str:token>/",  views.reset_password_view,       name="reset_password"),

    # Profile
    path("profile/",                     views.profile_view,              name="profile"),

    # Admin
    path("users/",                       views.user_list_view,            name="user_list"),
    path("users/<int:pk>/approve/",      views.approve_user_view,         name="approve_user"),
    path("users/<int:pk>/toggle/",       views.toggle_user_status,        name="toggle_user"),
    
    path("check-username/",              views.check_username_availability,   name="check_username"),
    path("suggest-username/",            views.suggest_usernames,             name="suggest_username"),
    path("check-student-id/",            views.check_student_id_availability, name="check_student_id"),
]
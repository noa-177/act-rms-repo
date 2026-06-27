"""
accounts/forms.py
All authentication and profile management forms.
"""

import os
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Submit, Row, Column, Field, HTML

from .models import User


class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={"placeholder": "you@act.edu.et", "autofocus": True}),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Enter your password"}),
    )
    remember_me = forms.BooleanField(required=False, label="Keep me signed in")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False   # template already provides the <form> tag
        self.helper.layout = Layout(
            Field("username"),
            Field("password"),
            Field("remember_me"),
            Submit("submit", "Sign In", css_class="btn btn-primary btn-lg w-100 mt-3"),
        )


class RegistrationForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Minimum 12 characters", "id": "id_password1"}),
    )
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Re-enter password"}),
    )

    class Meta:
        model = User
        fields = [
            "first_name", "last_name", "username", "email",
            "role", "student_id", "department", "phone",
        ]
        widgets = {
            "role": forms.Select(attrs={"class": "form-select"}),
            "department": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].choices = [
            c for c in User.Role.choices if c[0] != User.Role.ADMIN
        ]
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True
        self.helper = FormHelper()
        self.helper.form_tag = False   # template already provides the <form> tag
        self.helper.layout = Layout(
            Row(
                Column("first_name", css_class="col-md-6"),
                Column("last_name", css_class="col-md-6"),
            ),
            Row(
                Column("username", css_class="col-md-6"),
                Column("email", css_class="col-md-6"),
            ),
            Row(
                Column("role", css_class="col-md-6"),
                Column("department", css_class="col-md-6"),
            ),
            Row(
                Column("student_id", css_class="col-md-6"),
                Column("phone", css_class="col-md-6"),
            ),
            Row(
                Column("password1", css_class="col-md-6"),
                Column("password2", css_class="col-md-6"),
            ),
            Submit("submit", "Create Account", css_class="btn btn-primary btn-lg w-100 mt-3"),
        )
        
    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        student_id = cleaned.get("student_id")

        if role == User.Role.STUDENT and not student_id:
            self.add_error("student_id", "Student ID is required for student accounts.")
        elif role != User.Role.STUDENT and student_id:
            # Non-students should never carry a student ID
            cleaned["student_id"] = ""

        return cleaned

    def clean_password2(self):
        p1 = self.cleaned_data.get("password1", "")
        p2 = self.cleaned_data.get("password2", "")
        if p1 != p2:
            raise forms.ValidationError("Passwords do not match.")
        validate_password(p1)
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        user.is_approved = False
        user.is_active = True
        if commit:
            user.save()
        return user


class ProfileUpdateForm(forms.ModelForm):
    """
    SECURITY: only safe, non-sensitive fields are editable here.
    Email, username, role, student_id, and department are intentionally
    excluded — those require administrator action to change.
    """

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone", "bio", "avatar"]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 3, "placeholder": "Tell us a little about yourself..."}),
            "phone": forms.TextInput(attrs={"placeholder": "+251 9XX XXX XXX"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False   # IMPORTANT — avoids nested <form> bug
        self.helper.layout = Layout(
            Row(
                Column("first_name", css_class="col-md-6"),
                Column("last_name", css_class="col-md-6"),
            ),
            Field("phone"),
            Field("bio"),
            Field("avatar"),
            Submit("update_profile", "Update Profile", css_class="btn btn-primary mt-3"),
        )

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and hasattr(avatar, "size"):
            ext = os.path.splitext(avatar.name)[1].lower()
            allowed = [".jpg", ".jpeg", ".png", ".gif", ".webp"]
            if ext not in allowed:
                raise forms.ValidationError(
                    "Only image files allowed: JPG, PNG, GIF, WEBP"
                )
            if avatar.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Image must be under 5 MB.")
        return avatar


class PasswordChangeForm(forms.Form):
    current_password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control"}))
    new_password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control", "id": "id_password1"}))
    confirm_password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control"}))

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_current_password(self):
        current = self.cleaned_data.get("current_password")
        if not self.user.check_password(current):
            raise forms.ValidationError("Current password is incorrect.")
        return current

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password")
        p2 = cleaned.get("confirm_password")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("New passwords do not match.")
        if p1:
            validate_password(p1, self.user)
        return cleaned
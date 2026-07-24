"""
accounts/forms.py
Authentication and profile management forms.
Updated for BSC-CS, BSC-BA, MSC-CS, MSC-BA programs.
"""

import os
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Row, Column, Field, Submit, HTML

from .models import User


class LoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(attrs={
            "placeholder":   "you@act.edu.et",
            "autofocus":     True,
            "class":         "form-control form-control-lg",
        }),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Enter your password",
            "class":       "form-control form-control-lg",
        }),
    )
    remember_me = forms.BooleanField(required=False, label="Keep me signed in")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            Field("username"), Field("password"), Field("remember_me"),
        )


# Student ID format hint per program
STUDENT_ID_HINTS = {
    "bsc_cs": "e.g. 001/BSC-CS-B1/2022",
    "bsc_ba": "e.g. 001/BSC-BA-B1/2022",
    "msc_cs": "e.g. 001/MSC-CS-B1/2024",
    "msc_ba": "e.g. 001/MSC-BA-B1/2024",
}


class RegistrationForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Minimum 12 characters",
            "id": "id_password1",
            "class": "form-control",
        }),
    )
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Re-enter password",
            "class": "form-control",
            "id": "id_password2",
        }),
    )

    class Meta:
        model  = User
        fields = [
            "first_name", "last_name", "username", "email",
            "role", "student_id", "department", "phone",
        ]
        widgets = {
            "role":       forms.Select(attrs={"class": "form-select", "id": "id_role"}),
            "department": forms.Select(attrs={"class": "form-select"}),
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name":  forms.TextInput(attrs={"class": "form-control"}),
            "username":   forms.TextInput(attrs={"class": "form-control", "id": "id_username"}),
            "email":      forms.EmailInput(attrs={"class": "form-control"}),
            "student_id": forms.TextInput(attrs={
                "class":       "form-control",
                "id":          "id_student_id",
                "placeholder": "NNN/PROGRAM-BX/YYYY",
            }),
            "phone":      forms.TextInput(attrs={"class": "form-control", "placeholder": "+251 9XX XXX XXX"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Exclude admin, dean, dept_head — those are assigned by admins
        self.fields["role"].choices = [
            c for c in User.Role.choices
            if c[0] not in [User.Role.ADMIN, User.Role.DEAN, User.Role.DEPT_HEAD]
        ]
        self.fields["first_name"].required = True
        self.fields["last_name"].required  = True
        # Only show CS and BA departments
        from repository.models import Department
        self.fields["department"].queryset = Department.objects.filter(
            code__in=["CS", "BA"]
        ).order_by("name")
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            Row(
                Column("first_name", css_class="col-md-6"),
                Column("last_name",  css_class="col-md-6"),
            ),
            Row(
                Column("username", css_class="col-md-6"),
                Column("email",    css_class="col-md-6"),
            ),
            Row(
                Column("role",       css_class="col-md-6"),
                Column("department", css_class="col-md-6"),
            ),
            Row(
                Column("student_id", css_class="col-md-6"),
                Column("phone",      css_class="col-md-6"),
            ),
            Row(
                Column("password1", css_class="col-md-6"),
                Column("password2", css_class="col-md-6"),
            ),
        )

    def clean(self):
        cleaned = super().clean()
        role       = cleaned.get("role")
        student_id = cleaned.get("student_id", "").strip()

        if role == User.Role.STUDENT:
            if not student_id:
                self.add_error("student_id", "Student ID is required for student accounts.")
        else:
            cleaned["student_id"] = None   # Non-students never carry a Student ID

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
        user.is_approved      = False
        user.is_active        = True
        if commit:
            user.save()
        return user


class ProfileUpdateForm(forms.ModelForm):
    """Only safe non-sensitive fields are editable here."""

    class Meta:
        model  = User
        fields = ["first_name", "last_name", "phone", "bio", "avatar"]
        widgets = {
            "bio":    forms.Textarea(attrs={"rows": 3, "placeholder": "Tell us about yourself..."}),
            "phone":  forms.TextInput(attrs={"placeholder": "+251 9XX XXX XXX"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            Row(
                Column("first_name", css_class="col-md-6"),
                Column("last_name",  css_class="col-md-6"),
            ),
            Field("phone"),
            Field("bio"),
            Field("avatar"),
        )

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and hasattr(avatar, "size"):
            ext     = os.path.splitext(avatar.name)[1].lower()
            allowed = [".jpg", ".jpeg", ".png", ".gif", ".webp"]
            if ext not in allowed:
                raise forms.ValidationError("Only JPG, PNG, GIF, WEBP images are allowed.")
            if avatar.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Image must be under 5 MB.")
        return avatar


class PasswordChangeForm(forms.Form):
    current_password  = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control"})
    )
    new_password      = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control", "id": "id_password1"})
    )
    confirm_password  = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control"})
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_current_password(self):
        if not self.user.check_password(self.cleaned_data.get("current_password")):
            raise forms.ValidationError("Current password is incorrect.")
        return self.cleaned_data["current_password"]

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password")
        p2 = cleaned.get("confirm_password")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("New passwords do not match.")
        if p1:
            validate_password(p1, self.user)
        return cleaned
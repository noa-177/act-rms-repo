"""
deadlines/forms.py
Admin forms for creating deadlines and acting on student submissions.
"""

from django import forms
from .models import Deadline, DeadlineSubmission


class DeadlineForm(forms.ModelForm):
    class Meta:
        model  = Deadline
        fields = [
            "department", "deadline_type", "title",
            "description", "due_date", "academic_year", "is_active",
        ]
        widgets = {
            "department":    forms.Select(attrs={"class": "form-select"}),
            "deadline_type": forms.Select(attrs={"class": "form-select"}),
            "title":         forms.TextInput(attrs={"class": "form-control"}),
            "description":   forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "due_date":      forms.DateTimeInput(
                attrs={"type": "datetime-local", "class": "form-control"}
            ),
            "academic_year": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. 2025/2026"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["description"].required   = False
        self.fields["academic_year"].required  = False


class SubmissionActionForm(forms.Form):
    """Admin action on one DeadlineSubmission row."""

    ACTION_CHOICES = [
        ("accept_late", "Accept Late Submission"),
        ("reject",      "Reject Submission"),
        ("extend",      "Extend Deadline for This Student"),
    ]

    action = forms.ChoiceField(choices=ACTION_CHOICES, widget=forms.HiddenInput())
    notes  = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        required=False,
    )
    extended_date = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "class": "form-control"}),
    )
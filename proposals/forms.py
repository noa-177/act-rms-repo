"""
proposals/forms.py
Forms for proposal submission, review, and comment.
ProposalSubmitForm now ONLY captures abstract + keywords —
title / research_area / department come from the approved ResearchTopic.
"""

import os
from django import forms
from django.conf import settings
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Submit, Row, Column, Field, HTML

from .models import Proposal, ProposalVersion, ProposalReview, ProposalComment


class ProposalSubmitForm(forms.ModelForm):
    """Title/research_area/department come from the approved topic — not editable here."""

    class Meta:
        model  = Proposal
        fields = ["abstract", "keywords"]
        widgets = {
            "abstract": forms.Textarea(attrs={
                "rows": 6,
                "placeholder": "Expand your approved topic abstract into a full proposal (250-500+ words)"
            }),
            "keywords": forms.TextInput(attrs={"placeholder": "keyword1, keyword2, keyword3"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            HTML('<h5 class="text-primary mb-3"><i class="bi bi-file-text me-2"></i>Full Proposal Details</h5>'),
            Field("abstract"),
            Field("keywords"),
            HTML('<p class="text-muted small">Separate keywords with commas</p>'),
        )


class ProposalFileForm(forms.ModelForm):
    class Meta:
        model  = ProposalVersion
        fields = ["file", "change_summary"]
        widgets = {
            "change_summary": forms.Textarea(attrs={
                "rows": 3, "placeholder": "Describe what changed in this version (for v2+)"
            }),
        }

    def __init__(self, *args, **kwargs):
        is_revision = kwargs.pop("is_revision", False)
        super().__init__(*args, **kwargs)
        self.fields["change_summary"].required = is_revision
        self.fields["file"].widget.attrs.update({"class": "form-control"})
        self.fields["change_summary"].widget.attrs.update({"class": "form-control"})

    def clean_file(self):
        file = self.cleaned_data.get("file")
        if file:
            ext = os.path.splitext(file.name)[1].lower()
            allowed = [".pdf", ".docx"]
            if ext not in allowed:
                raise forms.ValidationError("Only PDF and DOCX files are allowed.")
            max_size = 50 * 1024 * 1024
            if file.size > max_size:
                raise forms.ValidationError("File size must not exceed 50MB.")
        return file


class ExaminerAssignmentForm(forms.Form):
    examiners = forms.ModelMultipleChoiceField(
        queryset=None, widget=forms.CheckboxSelectMultiple,
        label="Select Examiners", required=True,
    )
    deadline = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}),
        required=False, label="Review Deadline (Optional)",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User
        self.fields["examiners"].queryset = User.objects.filter(
            role__in=["internal_examiner", "external_examiner"],
            is_active=True, is_approved=True,
        )


class ProposalReviewForm(forms.ModelForm):
    class Meta:
        model  = ProposalReview
        fields = [
            "recommendation", "summary_comments", "strengths", "weaknesses",
            "required_corrections", "optional_suggestions", "score",
        ]
        widgets = {
            "recommendation":       forms.Select(attrs={"class": "form-select"}),
            "summary_comments":     forms.Textarea(attrs={"rows": 4}),
            "strengths":            forms.Textarea(attrs={"rows": 3}),
            "weaknesses":           forms.Textarea(attrs={"rows": 3}),
            "required_corrections": forms.Textarea(attrs={"rows": 4}),
            "optional_suggestions": forms.Textarea(attrs={"rows": 3}),
            "score":                forms.NumberInput(attrs={"min": 0, "max": 100, "class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in ["strengths", "weaknesses", "required_corrections", "optional_suggestions", "score"]:
            self.fields[f].required = False
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            HTML('<h5 class="text-primary mb-3">Review Decision</h5>'),
            Row(Column("recommendation", css_class="col-md-6"), Column("score", css_class="col-md-6")),
            HTML('<hr><h5 class="text-primary mb-3">Detailed Review</h5>'),
            Field("summary_comments"),
            Row(Column("strengths", css_class="col-md-6"), Column("weaknesses", css_class="col-md-6")),
            Field("required_corrections"),
            Field("optional_suggestions"),
        )


class VerifyCorrectionsForm(forms.ModelForm):
    class Meta:
        model  = ProposalReview
        fields = ["corrections_verified", "verification_notes"]
        widgets = {"verification_notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["verification_notes"].required = False


class ProposalCommentForm(forms.ModelForm):
    class Meta:
        model  = ProposalComment
        fields = ["content", "is_private"]
        widgets = {"content": forms.Textarea(attrs={"rows": 3, "placeholder": "Write your comment here..."})}

    def __init__(self, user=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if user and not (user.is_examiner or user.is_admin_role):
            del self.fields["is_private"]
"""
chapters/forms.py
Dynamic forms for chapter package submission, advisor review,
and chapter template management.
"""

import os
from django import forms
from .models import ChapterTemplate, DocumentPackage, ChapterFile


class DocumentPackageSubmitForm(forms.Form):
    """
    Dynamically generates one file upload field per required chapter template.
    Built at runtime so any changes to ChapterTemplate instantly reflect here.
    """

    student_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control", "rows": 3,
            "placeholder": "Optional notes for your advisor about this submission...",
        }),
        label="Notes to Advisor",
    )

    def __init__(self, *args, chapter_templates=None, existing_files=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.chapter_templates = chapter_templates or []
        existing = {cf.chapter_template_id: cf for cf in (existing_files or [])}

        for template in self.chapter_templates:
            field_name = f"chapter_{template.pk}"
            self.fields[field_name] = forms.FileField(
                label=template.title,
                required=template.is_required,
                help_text=template.description or f"Upload your {template.title} file (PDF or DOCX)",
                widget=forms.FileInput(attrs={"class": "form-control", "accept": ".pdf,.docx"}),
            )
            # If this is a resubmission and a file already exists, mark as not required
            if template.pk in existing:
                self.fields[field_name].required = False
                self.fields[field_name].help_text += (
                    f" — ⚠ Leave blank to keep existing file: "
                    f"{existing[template.pk].filename}"
                )

    def clean(self):
        cleaned = super().clean()
        for template in self.chapter_templates:
            field_name = f"chapter_{template.pk}"
            file = cleaned.get(field_name)
            if file:
                ext = os.path.splitext(file.name)[1].lower()
                if ext not in [".pdf", ".docx"]:
                    self.add_error(
                        field_name,
                        f"{template.title}: only PDF and DOCX files are allowed."
                    )
                elif file.size > 50 * 1024 * 1024:
                    self.add_error(
                        field_name,
                        f"{template.title}: file exceeds the 50 MB limit."
                    )
        return cleaned


class PackageReviewForm(forms.Form):
    """
    Advisor reviews a DocumentPackage. Can provide notes per chapter
    and mark each as approved or needing revision. Final decision
    approves the whole package or sends it back.
    """

    DECISION_CHOICES = [
        ("approved", "Approve Package — Student may schedule defense"),
        ("revision_required", "Request Revisions — Send back to student"),
    ]

    overall_decision = forms.ChoiceField(
        choices=DECISION_CHOICES,
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
        label="Overall Decision",
    )
    advisor_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control", "rows": 4,
            "placeholder": "Overall feedback for the student...",
        }),
        label="Overall Notes",
    )

    def __init__(self, *args, chapter_files=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.chapter_files = chapter_files or []

        for cf in self.chapter_files:
            pk = cf.pk
            self.fields[f"chapter_approved_{pk}"] = forms.NullBooleanField(
                label=f"{cf.chapter_template.title} — Approved?",
                widget=forms.Select(
                    choices=[
                        ("unknown", "Pending Review"),
                        ("true",    "✅ Approved"),
                        ("false",   "⚠ Needs Revision"),
                    ],
                    attrs={"class": "form-select form-select-sm"},
                ),
                required=False,
            )
            self.fields[f"chapter_notes_{pk}"] = forms.CharField(
                label=f"Notes for {cf.chapter_template.title}",
                required=False,
                widget=forms.Textarea(attrs={
                    "class": "form-control form-control-sm", "rows": 2,
                    "placeholder": "Specific feedback for this chapter...",
                }),
            )


class ChapterTemplateForm(forms.ModelForm):
    """
    Department head or admin edits chapter template settings.
    Cannot change phase or chapter_number — only presentation/requirements.
    """

    class Meta:
        model = ChapterTemplate
        fields = ["title", "description", "is_required", "order"]
        widgets = {
            "title":       forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "order":       forms.NumberInput(attrs={"class": "form-control", "min": 1}),
        }


class ChapterTemplateCreateForm(forms.ModelForm):
    """Admin creates a new custom chapter template."""

    class Meta:
        model = ChapterTemplate
        fields = ["department", "phase", "chapter_number", "title", "description", "is_required", "order"]
        widgets = {
            "department":     forms.Select(attrs={"class": "form-select"}),
            "phase":          forms.Select(attrs={"class": "form-select"}),
            "chapter_number": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "title":          forms.TextInput(attrs={"class": "form-control"}),
            "description":    forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "order":          forms.NumberInput(attrs={"class": "form-control", "min": 1}),
        }


class ProgressApprovalForm(forms.Form):
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            "class": "form-control", "rows": 3,
            "placeholder": "Optional notes for the student about their readiness for Progress Defense...",
        }),
        label="Notes",
    )
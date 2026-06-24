"""
defense/forms.py
Forms for scheduling and recording defense sessions.
"""

from django import forms
from django.utils import timezone
from .models import ProposalDefense, FinalDefense, DefenseCorrection


class ProposalDefenseScheduleForm(forms.ModelForm):
    """Admin schedules a proposal defense."""

    class Meta:
        model  = ProposalDefense
        fields = [
            "defense_date", "defense_time", "room",
            "venue_notes", "internal_examiner",
            "external_examiner", "chairperson",
        ]
        widgets = {
            "defense_date":     forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "defense_time":     forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "room":             forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Room 201, Building A"}),
            "venue_notes":      forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "internal_examiner": forms.Select(attrs={"class": "form-select"}),
            "external_examiner": forms.Select(attrs={"class": "form-select"}),
            "chairperson":      forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User
        self.fields["internal_examiner"].queryset = User.objects.filter(
            role="internal_examiner", is_active=True
        )
        self.fields["external_examiner"].queryset = User.objects.filter(
            role="external_examiner", is_active=True
        )
        self.fields["chairperson"].queryset = User.objects.filter(
            role__in=["admin", "advisor"], is_active=True
        )
        self.fields["chairperson"].required      = False
        self.fields["venue_notes"].required      = False
        self.fields["internal_examiner"].required = False
        self.fields["external_examiner"].required = False

    def clean_defense_date(self):
        date = self.cleaned_data.get("defense_date")
        if date and date < timezone.now().date():
            raise forms.ValidationError("Defense date cannot be in the past.")
        return date


class ProposalDefenseResultForm(forms.ModelForm):
    """Record the result of a proposal defense."""

    class Meta:
        model  = ProposalDefense
        fields = [
            "result", "score",
            "questions_asked", "examiner_comments",
            "corrections_required",
        ]
        widgets = {
            "result":               forms.Select(attrs={"class": "form-select"}),
            "score":                forms.NumberInput(attrs={"class": "form-control", "min": 0, "max": 100}),
            "questions_asked":      forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "List questions asked during the defense..."}),
            "examiner_comments":    forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "corrections_required": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["score"].required               = False
        self.fields["questions_asked"].required     = False
        self.fields["corrections_required"].required = False

        # Exclude PENDING from result choices
        self.fields["result"].choices = [
            c for c in ProposalDefense.Result.choices
            if c[0] != "pending"
        ]


class FinalDefenseScheduleForm(forms.ModelForm):
    """Admin schedules a final thesis defense."""

    class Meta:
        model  = FinalDefense
        fields = [
            "defense_date", "defense_time", "room",
            "venue_notes", "internal_examiner",
            "external_examiner", "advisor",
        ]
        widgets = {
            "defense_date":     forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "defense_time":     forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "room":             forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Main Hall, Block B"}),
            "venue_notes":      forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "internal_examiner": forms.Select(attrs={"class": "form-select"}),
            "external_examiner": forms.Select(attrs={"class": "form-select"}),
            "advisor":          forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User
        self.fields["internal_examiner"].queryset = User.objects.filter(
            role="internal_examiner", is_active=True
        )
        self.fields["external_examiner"].queryset = User.objects.filter(
            role="external_examiner", is_active=True
        )
        self.fields["advisor"].queryset = User.objects.filter(
            role="advisor", is_active=True
        )
        self.fields["venue_notes"].required      = False
        self.fields["advisor"].required          = False
        self.fields["internal_examiner"].required = False
        self.fields["external_examiner"].required = False

    def clean_defense_date(self):
        date = self.cleaned_data.get("defense_date")
        if date and date < timezone.now().date():
            raise forms.ValidationError("Defense date cannot be in the past.")
        return date


class FinalDefenseResultForm(forms.ModelForm):
    """Record the result of a final thesis defense."""

    class Meta:
        model  = FinalDefense
        fields = [
            "result", "score", "grade",
            "questions_asked", "examiner_comments",
            "corrections_required", "recommendation",
        ]
        widgets = {
            "result":               forms.Select(attrs={"class": "form-select"}),
            "score":                forms.NumberInput(attrs={"class": "form-control", "min": 0, "max": 100}),
            "grade":                forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. A, B+"}),
            "questions_asked":      forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "examiner_comments":    forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "corrections_required": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "recommendation":       forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["score"].required               = False
        self.fields["grade"].required               = False
        self.fields["questions_asked"].required     = False
        self.fields["corrections_required"].required = False
        self.fields["recommendation"].required      = False
        self.fields["result"].choices = [
            c for c in FinalDefense.Result.choices
            if c[0] != "pending"
        ]


class DefenseCorrectionForm(forms.ModelForm):
    """Student uploads corrected thesis after defense."""

    class Meta:
        model  = DefenseCorrection
        fields = ["file", "change_summary"]
        widgets = {
            "file":           forms.FileInput(attrs={"class": "form-control", "accept": ".pdf,.docx"}),
            "change_summary": forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Describe all corrections made..."}),
        }
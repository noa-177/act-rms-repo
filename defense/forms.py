"""
defense/forms.py
Defense scheduling, result recording, criteria scoring, and management.
"""

from django import forms
from .models import ProposalDefense, FinalDefense, DefenseCriterion, DefenseScore, DefenseCorrection


class ScheduleProposalDefenseForm(forms.ModelForm):
    class Meta:
        model  = ProposalDefense
        fields = [
            "defense_type", "defense_date", "defense_time", "room",
            "venue_notes", "internal_examiner", "external_examiner", "chairperson",
        ]
        widgets = {
            "defense_type":      forms.Select(attrs={"class": "form-select"}),
            "defense_date":      forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "defense_time":      forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "room":              forms.TextInput(attrs={"class": "form-control"}),
            "venue_notes":       forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "internal_examiner": forms.Select(attrs={"class": "form-select"}),
            "external_examiner": forms.Select(attrs={"class": "form-select"}),
            "chairperson":       forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User
        examiners = User.objects.filter(
            role__in=["internal_examiner", "external_examiner", "advisor"],
            is_active=True, is_approved=True,
        )
        self.fields["internal_examiner"].queryset = examiners
        self.fields["external_examiner"].queryset = examiners
        self.fields["chairperson"].queryset       = examiners
        for f in ["internal_examiner", "external_examiner", "chairperson", "venue_notes"]:
            self.fields[f].required = False


class ScheduleFinalDefenseForm(forms.ModelForm):
    class Meta:
        model  = FinalDefense
        fields = [
            "defense_date", "defense_time", "room", "venue_notes",
            "internal_examiner", "external_examiner", "chairperson",
        ]
        widgets = {
            "defense_date":      forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "defense_time":      forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "room":              forms.TextInput(attrs={"class": "form-control"}),
            "venue_notes":       forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "internal_examiner": forms.Select(attrs={"class": "form-select"}),
            "external_examiner": forms.Select(attrs={"class": "form-select"}),
            "chairperson":       forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User
        examiners = User.objects.filter(
            role__in=["internal_examiner", "external_examiner", "advisor"],
            is_active=True, is_approved=True,
        )
        self.fields["internal_examiner"].queryset = examiners
        self.fields["external_examiner"].queryset = examiners
        self.fields["chairperson"].queryset       = examiners
        for f in ["internal_examiner", "external_examiner", "chairperson", "venue_notes"]:
            self.fields[f].required = False


class Phase1DefenseResultForm(forms.ModelForm):
    class Meta:
        model  = ProposalDefense
        fields = ["result", "questions_asked", "general_comments"]
        widgets = {
            "result":           forms.Select(attrs={"class": "form-select"}),
            "questions_asked":  forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "general_comments": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["questions_asked"].required  = False
        self.fields["general_comments"].required = False


class ProgressDefenseResultForm(forms.ModelForm):
    class Meta:
        model  = ProposalDefense
        fields = ["progress_comments", "progress_is_satisfactory"]
        widgets = {
            "progress_comments": forms.Textarea(attrs={
                "class": "form-control", "rows": 6,
                "placeholder": "Summarize overall feedback on the student's demo and presentation...",
            }),
            "progress_is_satisfactory": forms.Select(
                choices=[(None, "— Select —"), (True, "Yes — Progress is satisfactory"), (False, "No — Needs more work")],
                attrs={"class": "form-select"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["progress_is_satisfactory"].required = False


class FinalDefenseResultForm(forms.ModelForm):
    class Meta:
        model  = FinalDefense
        fields = ["result", "questions_asked", "general_comments"]
        widgets = {
            "result":           forms.Select(attrs={"class": "form-select"}),
            "questions_asked":  forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "general_comments": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["questions_asked"].required  = False
        self.fields["general_comments"].required = False


class DefenseScoringForm(forms.Form):
    """
    Dynamically generates one score field + notes field per active criterion.
    Criteria are fetched at runtime so weight changes immediately reflect.
    """

    def __init__(self, *args, criteria=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.criteria = criteria or []
        for criterion in self.criteria:
            self.fields[f"score_{criterion.pk}"] = forms.FloatField(
                label=f"{criterion.name}",
                min_value=0, max_value=100,
                widget=forms.NumberInput(attrs={
                    "class": "form-control", "step": "0.5",
                    "placeholder": "0 – 100",
                }),
                help_text=criterion.description or "",
            )
            self.fields[f"notes_{criterion.pk}"] = forms.CharField(
                label="Notes",
                required=False,
                widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            )


class DefenseCriterionForm(forms.ModelForm):
    class Meta:
        model  = DefenseCriterion
        fields = ["name", "description", "weight", "applies_to", "is_active", "order"]
        widgets = {
            "name":        forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "weight":      forms.NumberInput(attrs={"class": "form-control", "step": "0.5", "min": 0, "max": 100}),
            "applies_to":  forms.Select(attrs={"class": "form-select"}),
            "order":       forms.NumberInput(attrs={"class": "form-control", "min": 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["description"].required = False


class DefenseCorrectionForm(forms.ModelForm):
    class Meta:
        model  = DefenseCorrection
        fields = ["student_notes", "file"]
        widgets = {
            "student_notes": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "file":          forms.FileInput(attrs={"class": "form-control"}),
        }
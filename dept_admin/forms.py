"""
dept_admin/forms.py
Forms for department head and dean administration pages.
"""

from django import forms
from .models import DepartmentSettings
from chapters.models import ChapterTemplate
from defense.models import DefenseCriterion


class DepartmentSettingsForm(forms.ModelForm):
    """Department Head edits scoring weights and grading thresholds."""

    class Meta:
        model = DepartmentSettings
        fields = [
            "bsc_advisor_weight", "bsc_examiner_weight", "bsc_external_required",
            "msc_internal_weight", "msc_external_weight",
            "grade_excellent_min", "grade_very_good_min",
            "grade_good_min", "grade_satisfactory_min",
        ]
        widgets = {
            f: forms.NumberInput(attrs={"class": "form-control", "step": "0.5"})
            for f in [
                "bsc_advisor_weight", "bsc_examiner_weight",
                "msc_internal_weight", "msc_external_weight",
                "grade_excellent_min", "grade_very_good_min",
                "grade_good_min", "grade_satisfactory_min",
            ]
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["bsc_external_required"].widget = forms.CheckboxInput(
            attrs={"class": "form-check-input"}
        )

    def clean(self):
        cleaned = super().clean()
        bsc_a = cleaned.get("bsc_advisor_weight", 0)
        bsc_e = cleaned.get("bsc_examiner_weight", 0)
        if abs((bsc_a + bsc_e) - 100.0) > 0.01:
            raise forms.ValidationError(
                f"BSC weights must sum to 100%. Currently: {bsc_a + bsc_e}%"
            )
        msc_i = cleaned.get("msc_internal_weight", 0)
        msc_e = cleaned.get("msc_external_weight", 0)
        if abs((msc_i + msc_e) - 100.0) > 0.01:
            raise forms.ValidationError(
                f"MSC weights must sum to 100%. Currently: {msc_i + msc_e}%"
            )
        return cleaned


class ChapterTemplateEditForm(forms.ModelForm):
    """Dept Head edits an existing chapter template."""
    class Meta:
        model = ChapterTemplate
        fields = ["title", "description", "is_required", "order"]
        widgets = {
            "title":       forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "order":       forms.NumberInput(attrs={"class": "form-control", "min": 1}),
        }


class CriterionEditForm(forms.ModelForm):
    """Dept Head edits an evaluation criterion."""
    class Meta:
        model = DefenseCriterion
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
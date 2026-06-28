"""
topics/forms.py
Topic submission and review forms.
Department is auto-assigned from the student in the view — not user-selectable.
"""

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Submit, Field, HTML

from .models import ResearchTopic


class ResearchTopicForm(forms.ModelForm):
    class Meta:
        model  = ResearchTopic
        fields = ["title", "abstract", "research_area", "keywords"]
        widgets = {
            "title":         forms.TextInput(attrs={"placeholder": "Proposed research title"}),
            "abstract":      forms.Textarea(attrs={"rows": 5, "placeholder": "Brief abstract (150-300 words)"}),
            "research_area": forms.TextInput(attrs={"placeholder": "e.g. Machine Learning, Public Health"}),
            "keywords":      forms.TextInput(attrs={"placeholder": "keyword1, keyword2, keyword3"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            HTML('<h5 class="text-primary mb-3"><i class="bi bi-lightbulb me-2"></i>Proposed Research Topic</h5>'),
            Field("title"),
            Field("abstract"),
            Field("research_area"),
            Field("keywords"),
            HTML('<p class="text-muted small">Separate keywords with commas</p>'),
        )


class TopicReviewForm(forms.Form):
    decision = forms.ChoiceField(
        choices=[("approved", "Approve Topic"), ("rejected", "Reject Topic")],
        widget=forms.HiddenInput(),
    )
    review_notes = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        required=False,
    )
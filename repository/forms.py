import os
from django import forms
from django.conf import settings
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Submit, Row, Column, Field, HTML
from .models import Thesis, Department, ResearchCategory, Keyword

CURRENT_YEAR = __import__("datetime").datetime.now().year
YEAR_CHOICES = [(y, y) for y in range(CURRENT_YEAR, 1990, -1)]


class ThesisUploadForm(forms.ModelForm):
    keyword_input = forms.CharField(
        required=False,
        label="Keywords",
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. machine learning, data mining",
            "class": "form-control",
        }),
        help_text="Separate keywords with commas",
    )
    year = forms.ChoiceField(choices=YEAR_CHOICES)

    class Meta:
        model  = Thesis
        fields = [
            "title", "abstract", "department",
            "course", "category", "year", "adviser", "file"
        ]
        widgets = {
            "title":    forms.TextInput(attrs={"placeholder": "Full thesis title"}),
            "abstract": forms.Textarea(attrs={
                "rows": 5,
                "placeholder": "250-500 word summary"
            }),
            "department": forms.Select(attrs={"class": "form-select"}),
            "course":     forms.Select(attrs={"class": "form-select"}),
            "category":   forms.Select(attrs={"class": "form-select"}),
            "adviser":    forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

        from accounts.models import User

        # FIXED: use new role names
        self.fields["adviser"].queryset = User.objects.filter(
            role__in=["advisor", "admin"],
            is_active=True,
            is_approved=True,
        )
        self.fields["adviser"].required  = False
        self.fields["course"].required   = False
        self.fields["category"].required = False

        if self.instance.pk:
            self.fields["keyword_input"].initial = ", ".join(
                self.instance.keywords.values_list("name", flat=True)
            )

        self.helper = FormHelper()
        self.helper.form_method  = "post"
        self.helper.form_enctype = "multipart/form-data"
        self.helper.layout = Layout(
            HTML('<h5 class="text-primary mb-3">Thesis Information</h5>'),
            Field("title"),
            Field("abstract"),
            Row(
                Column("department", css_class="col-md-6"),
                Column("course",     css_class="col-md-6"),
            ),
            Row(
                Column("category", css_class="col-md-6"),
                Column("year",     css_class="col-md-6"),
            ),
            Field("adviser"),
            Field("keyword_input"),
            HTML('<h5 class="text-primary mb-3 mt-4">Upload File</h5>'),
            Field("file"),
            HTML('<p class="text-muted small">Accepted: PDF, DOCX — Max size: 50 MB</p>'),
            Submit("submit", "Upload Thesis", css_class="btn btn-primary btn-lg mt-3"),
        )

    def clean_file(self):
        file = self.cleaned_data.get("file")
        if file:
            ext = os.path.splitext(file.name)[1].lower()
            if ext not in settings.THESIS_ALLOWED_EXTENSIONS:
                raise forms.ValidationError("Only PDF and DOCX files are allowed.")
            if file.size > settings.THESIS_MAX_FILE_SIZE_MB * 1024 * 1024:
                raise forms.ValidationError(
                    f"File must not exceed {settings.THESIS_MAX_FILE_SIZE_MB} MB."
                )
        return file

    def save(self, commit=True):
        thesis = super().save(commit=False)
        if self.user and not thesis.pk:
            thesis.uploaded_by = self.user
        file = self.cleaned_data.get("file")
        if file:
            thesis.file_size = file.size
            thesis.file_type = os.path.splitext(file.name)[1].lower().lstrip(".")
        if commit:
            thesis.save()
            self._save_keywords(thesis)
            self.save_m2m()
        return thesis

    def _save_keywords(self, thesis):
        raw = self.cleaned_data.get("keyword_input", "")
        thesis.keywords.clear()
        for kw_name in [k.strip().lower() for k in raw.split(",") if k.strip()]:
            kw, created = Keyword.objects.get_or_create(name=kw_name)
            if not created:
                Keyword.objects.filter(pk=kw.pk).update(
                    usage_count=kw.usage_count + 1
                )
            thesis.keywords.add(kw)


class ThesisSearchForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search",
        widget=forms.TextInput(attrs={
            "placeholder": "Title, author, keyword...",
            "class": "form-control form-control-lg"
        }),
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        required=False,
        empty_label="All Departments",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    category = forms.ModelChoiceField(
        queryset=ResearchCategory.objects.all(),
        required=False,
        empty_label="All Categories",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    year = forms.ChoiceField(
        choices=[("", "All Years")] + YEAR_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    sort = forms.ChoiceField(
        choices=[
            ("-created_at",  "Recently Added"),
            ("-view_count",  "Most Viewed"),
            ("title",        "Title A–Z"),
            ("-year",        "Year (Newest)"),
            ("year",         "Year (Oldest)"),
        ],
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
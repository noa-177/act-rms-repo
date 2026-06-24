import os
from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.urls import reverse


class Department(models.Model):
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    head = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="headed_departments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Course(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="courses")
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=20)
    description = models.TextField(blank=True)

    class Meta:
        unique_together = [("department", "code")]
        ordering = ["name"]

    def __str__(self):
        return f"{self.code} — {self.name}"


class Keyword(models.Model):
    name = models.CharField(max_length=100, unique=True, db_index=True)
    slug = models.SlugField(max_length=120, unique=True)
    usage_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class ResearchCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    color = models.CharField(max_length=7, default="#4a90d9")

    class Meta:
        verbose_name_plural = "Research Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


def thesis_upload_path(instance, filename):
    import uuid
    ext = os.path.splitext(filename)[1].lower()
    safe_name = uuid.uuid4().hex + ext
    dept_code = instance.department.code if instance.department else "general"
    return os.path.join("thesis_files", dept_code, safe_name)


class Thesis(models.Model):

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PENDING = "pending", _("Pending Review")
        APPROVED = "approved", _("Approved")
        REJECTED = "rejected", _("Rejected")
        ARCHIVED = "archived", _("Archived")

    title = models.CharField(max_length=500, db_index=True)
    abstract = models.TextField()
    slug = models.SlugField(max_length=520, unique=True, blank=True)

    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="thesis_set")
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True, related_name="thesis_set")
    category = models.ForeignKey(ResearchCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="thesis_set")
    keywords = models.ManyToManyField(Keyword, blank=True, related_name="thesis_set")

    authors = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="ThesisAuthor", related_name="thesis_set"
    )
    adviser = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="advised_thesis",
    )

    file = models.FileField(upload_to=thesis_upload_path, max_length=500)
    file_size = models.PositiveIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)
    file_type = models.CharField(max_length=10, blank=True)

    year = models.PositiveSmallIntegerField(db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name="uploaded_thesis",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="reviewed_thesis",
    )
    review_notes = models.TextField(blank=True)
    is_featured = models.BooleanField(default=False)
    view_count = models.PositiveIntegerField(default=0, db_index=True)
    extracted_text = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Thesis"
        verbose_name_plural = "Thesis Records"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["year", "status"]),
            models.Index(fields=["status", "-view_count"]),
            models.Index(fields=["-created_at"]),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("repository:thesis_detail", kwargs={"slug": self.slug})

    def get_viewer_url(self):
        return reverse("repository:thesis_viewer", kwargs={"slug": self.slug})

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            import uuid
            base_slug = slugify(self.title)[:480]
            self.slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"
        super().save(*args, **kwargs)

    def increment_view(self):
        Thesis.objects.filter(pk=self.pk).update(view_count=models.F("view_count") + 1)

    @property
    def file_size_mb(self):
        return round(self.file_size / (1024 * 1024), 2)

    @property
    def is_pdf(self):
        return self.file_type.lower() == "pdf"

    @property
    def author_names(self):
        return ", ".join(a.get_full_name() or a.username for a in self.authors.all())

    @property
    def plagiarism_score(self):
        report = self.plagiarism_reports.order_by("-checked_at").first()
        return report.similarity_score if report else None

    @property
    def is_plagiarism_flagged(self):
        score = self.plagiarism_score
        if score is None:
            return False
        return score >= settings.PLAGIARISM_THRESHOLD


class ThesisAuthor(models.Model):
    thesis = models.ForeignKey(Thesis, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        unique_together = [("thesis", "user")]
        ordering = ["order"]

    def __str__(self):
        return f"{self.user.get_full_name()} — {self.thesis.title[:60]}"


class ThesisView(models.Model):
    thesis = models.ForeignKey(Thesis, on_delete=models.CASCADE, related_name="views")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-viewed_at"]

    def __str__(self):
        return f"{self.user} viewed '{self.thesis.title[:40]}'"


class Bookmark(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookmarks")
    thesis = models.ForeignKey(Thesis, on_delete=models.CASCADE, related_name="bookmarks")
    created_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = [("user", "thesis")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} bookmarked '{self.thesis.title[:40]}'"


class Citation(models.Model):
    class Style(models.TextChoices):
        APA = "apa", "APA 7th"
        MLA = "mla", "MLA 9th"
        CHICAGO = "chicago", "Chicago 17th"
        IEEE = "ieee", "IEEE"

    thesis = models.ForeignKey(Thesis, on_delete=models.CASCADE, related_name="citations")
    style = models.CharField(max_length=20, choices=Style.choices)
    citation_text = models.TextField()
    generated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("thesis", "style")]

    def __str__(self):
        return f"{self.thesis.title[:40]} — {self.style}"
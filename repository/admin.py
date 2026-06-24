from django.contrib import admin
from .models import (
    Thesis, ThesisAuthor, Department, Course,
    Keyword, ResearchCategory, ThesisView, Bookmark, Citation
)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "head"]
    search_fields = ["name", "code"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "department"]
    list_filter = ["department"]


@admin.register(Keyword)
class KeywordAdmin(admin.ModelAdmin):
    list_display = ["name", "usage_count"]
    search_fields = ["name"]


@admin.register(ResearchCategory)
class ResearchCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "color"]


class ThesisAuthorInline(admin.TabularInline):
    model = ThesisAuthor
    extra = 1


@admin.register(Thesis)
class ThesisAdmin(admin.ModelAdmin):
    list_display = ["title", "department", "year", "status", "view_count", "is_featured", "created_at"]
    list_filter = ["status", "department", "year", "is_featured"]
    search_fields = ["title", "abstract"]
    inlines = [ThesisAuthorInline]
    readonly_fields = ["view_count", "created_at", "updated_at", "extracted_text"]
    actions = ["approve_selected", "reject_selected"]

    def approve_selected(self, request, queryset):
        from django.utils import timezone
        queryset.update(status=Thesis.Status.APPROVED, approved_at=timezone.now())
    approve_selected.short_description = "Approve selected thesis records"

    def reject_selected(self, request, queryset):
        queryset.update(status=Thesis.Status.REJECTED)
    reject_selected.short_description = "Reject selected thesis records"


@admin.register(ThesisView)
class ThesisViewAdmin(admin.ModelAdmin):
    list_display = ["thesis", "user", "viewed_at"]


@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ["user", "thesis", "created_at"]


@admin.register(Citation)
class CitationAdmin(admin.ModelAdmin):
    list_display = ["thesis", "style", "generated_at"]
from django.contrib import admin
from .models import ChapterTemplate, DocumentPackage, ChapterFile, ProgressDefenseApproval


class ChapterFileInline(admin.TabularInline):
    model = ChapterFile
    extra = 0
    readonly_fields = ["chapter_template", "file", "is_approved"]


@admin.register(ChapterTemplate)
class ChapterTemplateAdmin(admin.ModelAdmin):
    list_display  = ["title", "phase", "chapter_number", "department", "is_required", "order"]
    list_filter   = ["phase", "department", "is_required"]
    search_fields = ["title"]


@admin.register(DocumentPackage)
class DocumentPackageAdmin(admin.ModelAdmin):
    list_display  = ["__str__", "package_type", "status", "version", "submitted_at", "advisor_approved_at"]
    list_filter   = ["package_type", "status"]
    inlines       = [ChapterFileInline]


@admin.register(ProgressDefenseApproval)
class ProgressDefenseApprovalAdmin(admin.ModelAdmin):
    list_display = ["proposal", "approved_by", "approved_at"]
from django.contrib import admin
from .models import (
    Proposal, ProposalVersion,
    ProposalExaminerAssignment,
    ProposalReview, ProposalComment,
)


class ProposalVersionInline(admin.TabularInline):
    model   = ProposalVersion
    extra   = 0
    readonly_fields = ["version_number", "file_size", "submitted_at"]


class ExaminerAssignmentInline(admin.TabularInline):
    model   = ProposalExaminerAssignment
    extra   = 0
    readonly_fields = ["assigned_at", "reviewed_at"]


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display    = ["title", "student", "department", "status", "version_count", "created_at"]
    list_filter     = ["status", "department"]
    search_fields   = ["title", "student__email"]
    readonly_fields = ["created_at", "updated_at", "submitted_at", "approved_at"]
    inlines         = [ProposalVersionInline, ExaminerAssignmentInline]


@admin.register(ProposalReview)
class ProposalReviewAdmin(admin.ModelAdmin):
    list_display = ["proposal", "examiner", "recommendation", "score", "submitted_at"]
    list_filter  = ["recommendation"]


@admin.register(ProposalComment)
class ProposalCommentAdmin(admin.ModelAdmin):
    list_display = ["proposal", "author", "is_private", "created_at"]
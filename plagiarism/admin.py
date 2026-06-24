from django.contrib import admin
from .models import PlagiarismReport, PlagiarismMatch


class PlagiarismMatchInline(admin.TabularInline):
    model = PlagiarismMatch
    extra = 0
    readonly_fields = [
        "matched_thesis", "cosine_similarity",
        "ngram_similarity", "overall_similarity"
    ]


@admin.register(PlagiarismReport)
class PlagiarismReportAdmin(admin.ModelAdmin):
    list_display = [
        "thesis", "similarity_score", "is_flagged",
        "status", "documents_compared", "checked_at"
    ]
    list_filter = ["is_flagged", "status"]
    search_fields = ["thesis__title"]
    readonly_fields = ["checked_at", "completed_at"]
    inlines = [PlagiarismMatchInline]


@admin.register(PlagiarismMatch)
class PlagiarismMatchAdmin(admin.ModelAdmin):
    list_display = ["report", "matched_thesis", "overall_similarity"]
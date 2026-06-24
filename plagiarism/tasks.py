"""
plagiarism/tasks.py
Plagiarism check tasks — run synchronously (swap for Celery later).

Two entry points:
  - run_plagiarism_check(thesis_pk)            -> checks a final THESIS
  - run_proposal_plagiarism_check(proposal_pk) -> checks a PROPOSAL
"""

from django.utils import timezone
from django.conf import settings


# ---------------------------------------------------------------------------
# THESIS plagiarism check
# ---------------------------------------------------------------------------

def run_plagiarism_check(thesis_pk: int, checked_by_pk: int = None) -> int:
    from repository.models import Thesis
    from plagiarism.models import PlagiarismReport, PlagiarismMatch
    from plagiarism.engine import compute_similarity
    from accounts.models import User

    try:
        thesis = Thesis.objects.get(pk=thesis_pk)
    except Thesis.DoesNotExist:
        return None

    report = PlagiarismReport.objects.create(
        thesis=thesis,
        checked_by=User.objects.get(pk=checked_by_pk) if checked_by_pk else None,
        status=PlagiarismReport.Status.RUNNING,
    )

    try:
        source_text = thesis.extracted_text
        if not source_text.strip():
            from repository.utils import extract_text_from_file
            source_text = extract_text_from_file(thesis.file.path)
            if source_text:
                Thesis.objects.filter(pk=thesis_pk).update(extracted_text=source_text)

        candidates = list(
            Thesis.objects.exclude(pk=thesis_pk)
            .exclude(extracted_text="")
            .values_list("pk", "extracted_text")
        )

        report.documents_compared = len(candidates)

        if not candidates:
            report.similarity_score = 0.0
            report.status = PlagiarismReport.Status.COMPLETED
            report.completed_at = timezone.now()
            report.save()
            return report.pk

        results = compute_similarity(source_text, candidates)

        max_score = 0.0
        for res in results[:10]:
            try:
                matched = Thesis.objects.get(pk=res["thesis_pk"])
            except Thesis.DoesNotExist:
                continue

            PlagiarismMatch.objects.create(
                report=report,
                matched_thesis=matched,
                cosine_similarity=res["cosine"],
                ngram_similarity=res["ngram"],
                overall_similarity=res["overall"],
                source_fragment=res["source_fragment"][:1000],
                matched_fragment=res["matched_fragment"][:1000],
            )
            if res["overall"] > max_score:
                max_score = res["overall"]

        threshold = settings.PLAGIARISM_THRESHOLD
        report.similarity_score = max_score
        report.is_flagged = max_score >= threshold
        report.status = PlagiarismReport.Status.COMPLETED
        report.completed_at = timezone.now()
        report.save()

        if settings.PLAGIARISM_AUTO_FLAG and report.is_flagged:
            _notify_admins_thesis(thesis, max_score)

    except Exception as exc:
        report.status = PlagiarismReport.Status.FAILED
        report.error_message = str(exc)
        report.save()
        raise

    return report.pk


# ---------------------------------------------------------------------------
# PROPOSAL plagiarism check
# ---------------------------------------------------------------------------

def run_proposal_plagiarism_check(proposal_pk: int) -> int:
    """
    Plagiarism check for a PROPOSAL (run automatically at submission,
    before the advisor reviews it).

    Compares the proposal text against:
      - All theses in the repository (with extracted text)
      - All OTHER proposals' extracted text
    """
    from proposals.models import Proposal
    from plagiarism.models import PlagiarismReport, PlagiarismMatch
    from plagiarism.engine import compute_similarity
    from repository.models import Thesis
    from repository.utils import extract_text_from_file

    try:
        proposal = Proposal.objects.get(pk=proposal_pk)
    except Proposal.DoesNotExist:
        return None

    version = proposal.current_version
    if not version:
        return None

    report = PlagiarismReport.objects.create(
        proposal=proposal,
        status=PlagiarismReport.Status.RUNNING,
    )

    try:
        source_text = extract_text_from_file(version.file.path)

        # Build a combined candidate list:
        #   ("thesis", pk, text)    -> can be linked via PlagiarismMatch
        #   ("proposal", pk, text)  -> similarity counted, but no FK match row
        candidates = []

        for pk, text in Thesis.objects.exclude(extracted_text="").values_list(
            "pk", "extracted_text"
        ):
            candidates.append(("thesis", pk, text))

        other_proposals = Proposal.objects.exclude(pk=proposal_pk).exclude(extracted_text="")
        for pk, text in other_proposals.values_list("pk", "extracted_text"):
            candidates.append(("proposal", pk, text))

        report.documents_compared = len(candidates)

        if not candidates:
            report.similarity_score = 0.0
            report.status = PlagiarismReport.Status.COMPLETED
            report.completed_at = timezone.now()
            report.save()
            # Cache extracted text even if no candidates yet
            proposal.extracted_text = source_text
            proposal.save(update_fields=["extracted_text"])
            return report.pk

        # compute_similarity expects [(index, text), ...]
        indexed_candidates = [(i, c[2]) for i, c in enumerate(candidates)]
        results = compute_similarity(source_text, indexed_candidates)

        max_score = 0.0
        for res in results[:10]:
            idx = res["thesis_pk"]   # this is our local index, not a real PK
            kind, real_pk, _text = candidates[idx]
            max_score = max(max_score, res["overall"])

            if kind == "thesis":
                try:
                    matched_thesis = Thesis.objects.get(pk=real_pk)
                    PlagiarismMatch.objects.create(
                        report=report,
                        matched_thesis=matched_thesis,
                        cosine_similarity=res["cosine"],
                        ngram_similarity=res["ngram"],
                        overall_similarity=res["overall"],
                        source_fragment=res["source_fragment"][:1000],
                        matched_fragment=res["matched_fragment"][:1000],
                    )
                except Thesis.DoesNotExist:
                    pass
            # NOTE: proposal-vs-proposal matches contribute to the score
            # but are not stored as PlagiarismMatch rows (that model requires
            # a Thesis FK). The score itself still reflects the comparison.

        threshold = settings.PLAGIARISM_THRESHOLD
        report.similarity_score = max_score
        report.is_flagged = max_score >= threshold
        report.status = PlagiarismReport.Status.COMPLETED
        report.completed_at = timezone.now()
        report.save()

        # Cache extracted text on the proposal for future comparisons
        proposal.extracted_text = source_text
        proposal.save(update_fields=["extracted_text"])

        if settings.PLAGIARISM_AUTO_FLAG and report.is_flagged:
            _notify_admins_proposal(proposal, max_score)

    except Exception as exc:
        report.status = PlagiarismReport.Status.FAILED
        report.error_message = str(exc)
        report.save()

    return report.pk


# ---------------------------------------------------------------------------
# Notification helpers
# ---------------------------------------------------------------------------

def _notify_admins_thesis(thesis, score: float):
    from django.core.mail import send_mail
    from accounts.models import User

    admins = User.objects.filter(role=User.Role.ADMIN, is_active=True)
    emails = list(admins.values_list("email", flat=True))
    if not emails:
        return

    send_mail(
        subject=f"[FLAGGED] Plagiarism Detected — {thesis.title[:60]}",
        message=(
            f"A thesis has been flagged for potential plagiarism.\n\n"
            f"Title: {thesis.title}\n"
            f"Author(s): {thesis.author_names}\n"
            f"Similarity Score: {score:.1f}%\n"
            f"Threshold: {settings.PLAGIARISM_THRESHOLD}%\n\n"
            f"Please review it in the admin dashboard."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=emails,
        fail_silently=True,
    )


def _notify_admins_proposal(proposal, score: float):
    from django.core.mail import send_mail
    from accounts.models import User

    admins = User.objects.filter(role=User.Role.ADMIN, is_active=True)
    emails = list(admins.values_list("email", flat=True))
    if not emails:
        return

    send_mail(
        subject=f"[FLAGGED] Plagiarism Detected in Proposal — {proposal.title[:60]}",
        message=(
            f"A research proposal has been flagged for potential plagiarism.\n\n"
            f"Title: {proposal.title}\n"
            f"Student: {proposal.student.get_full_name()}\n"
            f"Similarity Score: {score:.1f}%\n"
            f"Threshold: {settings.PLAGIARISM_THRESHOLD}%\n\n"
            f"Please review it in the admin dashboard."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=emails,
        fail_silently=True,
    )
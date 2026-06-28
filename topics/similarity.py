"""
topics/similarity.py
Similar Topic Detection — reuses the existing plagiarism engine
(TF-IDF cosine + N-gram) to compare a candidate topic's
title+abstract+keywords against:
  - other ResearchTopic submissions (excluding rejected ones)
  - approved Theses already in the repository

This is an EARLY WARNING check, not a hard plagiarism gate —
shown to the student at submission and to the reviewer at approval time.
"""

SIMILARITY_WARNING_THRESHOLD = 15  # percent


def find_similar_topics(title, abstract, keywords, exclude_topic_pk=None):
    from plagiarism.engine import compute_similarity
    from .models import ResearchTopic
    from repository.models import Thesis

    source_text = f"{title} {abstract} {keywords}"
    candidates = []  # (kind, real_pk, text, object)

    topics_qs = ResearchTopic.objects.exclude(status="rejected")
    if exclude_topic_pk:
        topics_qs = topics_qs.exclude(pk=exclude_topic_pk)

    for t in topics_qs.select_related("student"):
        candidates.append(("topic", t.pk, f"{t.title} {t.abstract} {t.keywords}", t))

    for th in Thesis.objects.filter(status="approved").select_related("uploaded_by"):
        candidates.append(("thesis", th.pk, f"{th.title} {th.abstract}", th))

    if not candidates:
        return []

    indexed = [(i, c[2]) for i, c in enumerate(candidates)]
    results = compute_similarity(source_text, indexed)

    output = []
    for res in results[:10]:
        idx = res["thesis_pk"]  # local index, not a real PK
        kind, real_pk, _text, obj = candidates[idx]
        if res["overall"] >= SIMILARITY_WARNING_THRESHOLD:
            owner = obj.student if kind == "topic" else obj.uploaded_by
            output.append({
                "kind":  kind,
                "object": obj,
                "owner": owner,
                "score": round(res["overall"], 1),
            })
    return output
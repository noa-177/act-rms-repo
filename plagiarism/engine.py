"""
Plagiarism Detection Engine
Algorithms: TF-IDF Cosine Similarity + N-gram Jaccard Similarity
100% original implementation — no external plagiarism APIs used.
"""

import re
import math
from collections import Counter
from typing import List, Tuple, Dict


STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "was", "are", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "that", "this", "these", "those",
    "it", "its", "he", "she", "they", "we", "you", "i", "my", "our",
    "your", "his", "her", "their", "as", "if", "so", "not", "no", "also",
    "both", "each", "more", "most", "than", "then", "when", "where",
    "which", "who", "how", "all", "any", "can", "into", "through",
    "before", "after", "about", "use", "used", "using", "such",
}


def preprocess(text: str) -> List[str]:
    """Lowercase, remove punctuation, filter stopwords."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return [w for w in text.split() if w and w not in STOPWORDS and len(w) > 2]


def get_ngrams(tokens: List[str], n: int = 5) -> List[Tuple]:
    """Generate n-gram tuples from token list."""
    return [tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


class TFIDFVectorizer:
    """Lightweight TF-IDF vectorizer — no sklearn required."""

    def __init__(self):
        self.idf: Dict[str, float] = {}

    def fit(self, corpus: List[List[str]]):
        N = len(corpus)
        df: Counter = Counter()
        for doc in corpus:
            df.update(set(doc))
        for term, freq in df.items():
            self.idf[term] = math.log((N + 1) / (freq + 1)) + 1.0
        return self

    def transform(self, tokens: List[str]) -> Dict[str, float]:
        tf = Counter(tokens)
        total = len(tokens) or 1
        return {
            term: (count / total) * self.idf[term]
            for term, count in tf.items()
            if term in self.idf
        }


def cosine_similarity(vec_a: Dict, vec_b: Dict) -> float:
    """Cosine similarity between two TF-IDF vectors."""
    if not vec_a or not vec_b:
        return 0.0
    dot = sum(vec_a.get(t, 0) * vec_b.get(t, 0) for t in vec_a)
    mag_a = math.sqrt(sum(v * v for v in vec_a.values()))
    mag_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def ngram_similarity(tokens_a: List[str], tokens_b: List[str], n: int = 5) -> float:
    """Jaccard similarity on n-gram sets."""
    if not tokens_a or not tokens_b:
        return 0.0
    set_a = set(get_ngrams(tokens_a, n))
    set_b = set(get_ngrams(tokens_b, n))
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union else 0.0


def find_matching_fragments(
    tokens_a: List[str],
    tokens_b: List[str],
    n: int = 8,
    top_k: int = 3
) -> List[str]:
    """Find top-k shared n-gram sequences between two documents."""
    ngrams_b = set(get_ngrams(tokens_b, n))
    matches = []
    i = 0
    while i <= len(tokens_a) - n:
        gram = tuple(tokens_a[i:i + n])
        if gram in ngrams_b:
            matches.append(" ".join(gram))
            i += n
        else:
            i += 1
        if len(matches) >= top_k:
            break
    return matches


def compute_similarity(
    source_text: str,
    candidate_texts: List[Tuple[int, str]],
    ngram_n: int = 5,
    tfidf_weight: float = 0.65,
    ngram_weight: float = 0.35,
) -> List[Dict]:
    """
    Compare source_text against all candidate_texts.
    Returns list of result dicts sorted by overall_similarity descending.
    """
    if not source_text.strip() or not candidate_texts:
        return []

    source_tokens = preprocess(source_text)
    candidate_token_lists = [preprocess(text) for _, text in candidate_texts]
    all_token_lists = [source_tokens] + candidate_token_lists

    vectorizer = TFIDFVectorizer()
    vectorizer.fit(all_token_lists)

    source_vec = vectorizer.transform(source_tokens)
    results = []

    for (pk, _), cand_tokens in zip(candidate_texts, candidate_token_lists):
        cand_vec = vectorizer.transform(cand_tokens)
        cos = cosine_similarity(source_vec, cand_vec) * 100
        ngram = ngram_similarity(source_tokens, cand_tokens, n=ngram_n) * 100
        overall = (tfidf_weight * cos) + (ngram_weight * ngram)
        fragments = find_matching_fragments(source_tokens, cand_tokens, n=ngram_n)
        fragment = fragments[0] if fragments else ""

        results.append({
            "thesis_pk": pk,
            "cosine": round(cos, 2),
            "ngram": round(ngram, 2),
            "overall": round(overall, 2),
            "source_fragment": fragment,
            "matched_fragment": fragment,
        })

    results.sort(key=lambda x: x["overall"], reverse=True)
    return results
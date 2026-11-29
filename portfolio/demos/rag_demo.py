"""Portfolio 2: Local TF-IDF + Cosine Similarity RAG Retrieval with Abstention & Citations."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass


@dataclass
class Chunk:
    source: str
    chunk_id: int
    text: str


def chunk_document(text: str, source: str, max_words: int = 40) -> list[Chunk]:
    """Split a document into overlapping word chunks."""
    words = text.split()
    chunks: list[Chunk] = []
    step = max(1, max_words - 10)
    for idx, start in enumerate(range(0, len(words), step)):
        piece = " ".join(words[start : start + max_words])
        if piece:
            chunks.append(Chunk(source=source, chunk_id=idx, text=piece))
    return chunks


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def retrieve_and_answer(
    query: str,
    chunks: list[Chunk],
    min_score: float = 0.15,
) -> dict[str, object]:
    """Rank chunks using TF-IDF cosine similarity and abstain if below threshold."""
    if not chunks:
        return {"answered": False, "answer": "Insufficient evidence in provided documents.", "citations": []}

    doc_tokens = [_tokenize(c.text) for c in chunks]
    df: Counter[str] = Counter()
    for toks in doc_tokens:
        df.update(set(toks))

    n_docs = len(chunks)
    q_toks = _tokenize(query)
    if not q_toks:
        return {"answered": False, "answer": "Insufficient evidence in provided documents.", "citations": []}

    def tfidf_vec(toks: list[str]) -> dict[str, float]:
        tf = Counter(toks)
        total = len(toks) or 1
        return {t: (cnt / total) * math.log((n_docs + 1) / (df[t] + 1) + 1) for t, cnt in tf.items()}

    q_vec = tfidf_vec(q_toks)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: list[tuple[float, Chunk]] = []
    for chunk, toks in zip(chunks, doc_tokens):
        d_vec = tfidf_vec(toks)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        dot = sum(q_vec.get(t, 0.0) * d_vec.get(t, 0.0) for t in q_vec)
        sim = dot / (q_norm * d_norm)
        scored.append((sim, chunk))

    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best_chunk = scored[0]
    if best_score < min_score:
        return {
            "answered": False,
            "answer": "Insufficient evidence in provided documents.",
            "citations": [],
            "max_score": round(best_score, 4),
        }
    return {
        "answered": True,
        "answer": best_chunk.text,
        "citations": [f"{best_chunk.source}#chunk-{best_chunk.chunk_id}"],
        "max_score": round(best_score, 4),
    }


if __name__ == "__main__":
    docs = chunk_document(
        "Contra supports Vietnam VND local bank transfer with a $2 withdrawal fee. "
        "Upwork requires purchasing Connects before submitting proposals.",
        source="platform_policy.md",
    )
    print(retrieve_and_answer("Does Contra support Vietnam bank transfer?", docs))
    print(retrieve_and_answer("What is the weather on Mars?", docs))

"""Portfolio Demo 2: Zero-API Grounded Document Q&A with Exact Citations."""

from __future__ import annotations

import re


def answer_with_citation(query: str, docs: list[dict[str, str]]) -> dict[str, str]:
    """Return the best-matching document snippet and exact source citation."""
    q_tokens = set(re.findall(r"\w+", query.lower()))
    best_doc: dict[str, str] | None = None
    best_score = 0
    for doc in docs:
        d_tokens = set(re.findall(r"\w+", doc["text"].lower()))
        score = len(q_tokens & d_tokens)
        if score > best_score:
            best_score = score
            best_doc = doc
    if not best_doc:
        return {"answer": "No grounded answer found in provided documents.", "source": "none"}
    return {"answer": best_doc["text"], "source": best_doc["source"]}


if __name__ == "__main__":
    corpus = [
        {"source": "policy.md#L1", "text": "Contra supports Vietnam VND local bank transfer with a $2 withdrawal fee."},
        {"source": "upwork.md#L1", "text": "Upwork requires purchasing Connects before submitting proposals."},
    ]
    print(answer_with_citation("Does Contra support Vietnam bank transfer?", corpus))

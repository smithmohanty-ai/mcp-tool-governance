"""A tiny synthetic document store. Swap for your content system behind the same functions."""

from __future__ import annotations

from typing import Callable

DOCS = [
    {"id": "fin-001", "collection": "finance", "title": "Q3 vendor invoice summary",
     "body": "Top vendors by spend: Acme Office Supply, Riverbend Electric. AP contact ap@acme.example."},
    {"id": "fin-002", "collection": "finance", "title": "Wire instructions update",
     "body": "Remit to account #00123456789. Questions: (919) 555-0142."},
    {"id": "hr-001", "collection": "hr", "title": "Onboarding packet, J. Rivera",
     "body": "Employee SSN 123-45-6789 on file. Start date 2026-11-03."},
    {"id": "hr-002", "collection": "hr", "title": "Benefits enrollment window",
     "body": "Open enrollment runs through December 15."},
    {"id": "leg-001", "collection": "legal", "title": "Master services agreement, Northwind",
     "body": "Term 36 months. Invoice disputes must be raised within 30 days."},
]

Allowed = Callable[[str], bool]


def list_collections(allowed: Allowed) -> list[dict]:
    names = sorted({d["collection"] for d in DOCS})
    return [{"name": n, "documents": sum(d["collection"] == n for d in DOCS)} for n in names if allowed(n)]


def search_documents(query: str, allowed: Allowed, collection: str | None = None, limit: int = 5) -> list[dict]:
    terms = [t for t in query.lower().split() if t]
    hits = []
    for d in DOCS:
        if collection and d["collection"] != collection:
            continue
        if not allowed(d["collection"]):  # never leak titles from collections the role can't read
            continue
        text = (d["title"] + " " + d["body"]).lower()
        score = sum(text.count(t) for t in terms)
        if score:
            hits.append({"id": d["id"], "collection": d["collection"], "title": d["title"], "score": score})
    hits.sort(key=lambda h: -h["score"])
    return hits[:limit]


def get_document(doc_id: str, allowed: Allowed) -> dict:
    for d in DOCS:
        if d["id"] == doc_id:
            if not allowed(d["collection"]):
                # same message as not-found, so roles can't probe which IDs exist
                raise LookupError(f"document '{doc_id}' not found")
            return dict(d)
    raise LookupError(f"document '{doc_id}' not found")


def collection_of_doc(doc_id: str) -> str | None:
    return next((d["collection"] for d in DOCS if d["id"] == doc_id), None)

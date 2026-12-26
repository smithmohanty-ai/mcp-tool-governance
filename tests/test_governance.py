import asyncio
import hashlib
import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from mcp_tool_governance import corpus
from mcp_tool_governance.governance import AuditLog, Governor, Policy, PolicyDenied
from mcp_tool_governance.server import DEFAULT_POLICY, build_server


@pytest.fixture
def gov():
    return Governor(Policy.load(DEFAULT_POLICY), AuditLog(None))


def test_unknown_tool_for_role_is_denied_and_audited(gov):
    with pytest.raises(PolicyDenied):
        gov.call("auditor", "get_document", {"doc_id": "fin-001"}, corpus.get_document)
    assert gov.audit.records[-1]["decision"] == "deny"


def test_unknown_role_is_denied(gov):
    with pytest.raises(PolicyDenied):
        gov.call("intern", "list_collections", {}, corpus.list_collections)


@pytest.mark.parametrize("role, expected", [
    ("analyst", {"finance", "legal"}),
    ("hr_partner", {"hr"}),
    ("auditor", {"finance", "hr", "legal"}),  # "*" grants every collection
])
def test_list_collections_shows_only_readable_collections(gov, role, expected):
    # Collections outside the role's policy must not appear at all, not even as names.
    listed = gov.call(role, "list_collections", {}, corpus.list_collections)
    assert {c["name"] for c in listed} == expected
    assert all(c["documents"] > 0 for c in listed)
    assert gov.audit.records[-1]["decision"] == "allow"


def test_search_never_returns_titles_from_unreadable_collections(gov):
    hits = gov.call("analyst", "search_documents", {"query": "enrollment onboarding invoice", "limit": 10},
                    corpus.search_documents)
    assert hits and all(h["collection"] in {"finance", "legal"} for h in hits)


def test_explicit_collection_outside_policy_is_denied(gov):
    with pytest.raises(PolicyDenied):
        gov.call("analyst", "search_documents", {"query": "x", "collection": "hr"}, corpus.search_documents,
                 collection_of=lambda a: a.get("collection"))


def test_get_document_outside_policy_looks_like_not_found(gov):
    with pytest.raises(LookupError, match="not found"):
        gov.call("analyst", "get_document", {"doc_id": "hr-001"}, corpus.get_document)
    assert gov.audit.records[-1]["decision"] == "error"


def test_pii_redacted_for_uncleared_role(gov):
    doc = gov.call("analyst", "get_document", {"doc_id": "fin-002"}, corpus.get_document)
    assert "00123456789" not in doc["body"] and "555-0142" not in doc["body"]
    assert gov.audit.records[-1]["redactions"] == {"PHONE": 1, "ACCOUNT": 1}


def test_pii_visible_for_cleared_role(gov):
    doc = gov.call("hr_partner", "get_document", {"doc_id": "hr-001"}, corpus.get_document)
    assert "123-45-6789" in doc["body"]


def test_limit_is_capped_by_policy(gov):
    seen = {}

    def fake_search(query, allowed, collection=None, limit=5):
        seen["limit"] = limit
        return []

    gov.call("analyst", "search_documents", {"query": "x", "limit": 500}, fake_search)
    assert seen["limit"] == 5


@pytest.mark.parametrize("asked", [-1, -40, 0])
def test_non_positive_limit_cannot_bypass_the_cap(gov, asked):
    # A negative slice bound (hits[:-1]) returns almost everything, so the cap
    # must clamp from below as well as above.
    def fake_search(query, allowed, collection=None, limit=5):
        return list(range(50))[:limit]

    hits = gov.call("analyst", "search_documents", {"query": "x", "limit": asked}, fake_search)
    assert hits == []


def test_audit_log_hashes_arguments(tmp_path):
    path = tmp_path / "audit.jsonl"
    g = Governor(Policy.load(DEFAULT_POLICY), AuditLog(path))
    g.call("analyst", "search_documents", {"query": "wire instructions"}, corpus.search_documents)
    rec = json.loads(path.read_text().splitlines()[0])
    assert "wire" not in json.dumps(rec)
    assert len(rec["args_hmac"]) == 16


def test_audit_digest_is_keyed_so_guessable_arguments_cannot_be_reversed():
    # Doc ids and short queries come from a small space. A plain SHA-256 of them can be
    # reversed by hashing every candidate, so the digest must depend on a secret key.
    args = {"doc_id": "hr-001"}
    plain = hashlib.sha256(json.dumps(args, sort_keys=True).encode()).hexdigest()[:16]
    a, b = AuditLog(None, key=b"k1"), AuditLog(None, key=b"k2")
    assert a.digest(args) != plain
    assert a.digest(args) != b.digest(args)
    # Same key, same arguments: records can still be correlated within one log.
    assert a.digest(args) == AuditLog(None, key=b"k1").digest(dict(args))


def test_mcp_server_end_to_end():
    server, gov = build_server("analyst")

    async def go():
        names = {t.name for t in await server.list_tools()}
        ok = await server.call_tool("get_document", {"doc_id": "fin-002"})
        with pytest.raises(ToolError, match="may not read collection 'hr'"):
            await server.call_tool("search_documents", {"query": "x", "collection": "hr"})
        return names, ok

    names, ok = asyncio.run(go())
    assert names == {"list_collections", "search_documents", "get_document"}
    assert not ok.is_error and "[ACCOUNT]" in ok.content[0].text
    assert [r["decision"] for r in gov.audit.records] == ["allow", "deny"]


def test_error_audit_record_does_not_echo_raw_arguments(gov):
    # Tool errors often quote their input ("document 'hr-001' not found").
    # The audit log must keep only the hash, so the reason carries no exception text.
    with pytest.raises(LookupError):
        gov.call("analyst", "get_document", {"doc_id": "hr-001"}, corpus.get_document)
    rec = gov.audit.records[-1]
    assert rec["decision"] == "error"
    assert "hr-001" not in json.dumps(rec)
    assert rec["reason"] == "LookupError"

"""Policy, redaction and audit, kept separate from the MCP transport.

Every tool call goes through `Governor.call`, which:
  1. checks the caller's role may use the tool (allowlist, deny by default)
  2. checks argument-level policy (collections the role may read, result caps)
  3. runs the tool
  4. redacts PII from the result unless the role is cleared for it
  5. writes one audit record, whether the call was allowed or denied
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


class PolicyDenied(PermissionError):
    pass


@dataclass
class RolePolicy:
    tools: list[str]
    collections: list[str] = field(default_factory=list)  # "*" means all
    max_results: int = 5
    see_pii: bool = False

    def can_read(self, collection: str) -> bool:
        return "*" in self.collections or collection in self.collections


@dataclass
class Policy:
    roles: dict[str, RolePolicy]

    @classmethod
    def load(cls, path: str | Path) -> "Policy":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls({name: RolePolicy(**spec) for name, spec in raw["roles"].items()})

    def for_role(self, role: str) -> RolePolicy:
        if role not in self.roles:
            raise PolicyDenied(f"unknown role '{role}'")
        return self.roles[role]


_PII = [
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("PHONE", re.compile(r"(?<!\d)\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")),
    ("ACCOUNT", re.compile(r"\b(?:acct|account)\s*#?\s*\d{6,}\b", re.I)),
]


def redact(value: Any, counts: dict[str, int]) -> Any:
    """Recursively redact strings inside dicts and lists."""
    if isinstance(value, str):
        for label, pat in _PII:
            value, n = pat.subn(f"[{label}]", value)
            if n:
                counts[label] = counts.get(label, 0) + n
        return value
    if isinstance(value, list):
        return [redact(v, counts) for v in value]
    if isinstance(value, dict):
        return {k: redact(v, counts) for k, v in value.items()}
    return value


class AuditLog:
    """Append-only JSONL. Arguments are stored as a keyed digest so the log itself doesn't leak queries.

    The digest is an HMAC, not a bare hash: doc ids and short queries come from a small space,
    and a plain SHA-256 of them can be reversed by hashing every candidate. Pass the same `key`
    across restarts to correlate records between runs; without one, a random key is drawn per
    process, so identical calls still match within one run but not across runs.
    """

    def __init__(self, path: str | Path | None, key: bytes | None = None):
        self.path = Path(path) if path else None
        self.records: list[dict] = []
        self._key = key or os.urandom(32)

    def digest(self, args: dict) -> str:
        msg = json.dumps(args, sort_keys=True).encode()
        return hmac.new(self._key, msg, hashlib.sha256).hexdigest()[:16]

    def write(self, **rec: Any) -> None:
        rec = {"ts": round(time.time(), 3), **rec}
        self.records.append(rec)
        if self.path:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")


class Governor:
    def __init__(self, policy: Policy, audit: AuditLog):
        self.policy = policy
        self.audit = audit

    def call(self, role: str, tool: str, args: dict, fn: Callable[..., Any],
             collection_of: Callable[[dict], str | None] | None = None) -> Any:
        base = {"role": role, "tool": tool, "args_hmac": self.audit.digest(args)}
        try:
            rp = self.policy.for_role(role)
            if tool not in rp.tools:
                raise PolicyDenied(f"role '{role}' may not call '{tool}'")
            coll = collection_of(args) if collection_of else None
            if coll is not None and not rp.can_read(coll):
                raise PolicyDenied(f"role '{role}' may not read collection '{coll}'")
            if "limit" in args:
                # Clamp both ends: a negative limit would act as a negative slice
                # bound in the tool (hits[:-1]) and return nearly everything.
                args = {**args, "limit": max(0, min(int(args["limit"]), rp.max_results))}
            result = fn(**args, allowed=rp.can_read)
        except PolicyDenied as exc:
            self.audit.write(**base, decision="deny", reason=str(exc))
            raise
        except Exception as exc:
            # Record the exception type only: tool error messages often quote their
            # arguments (a doc id, a query), which the audit log must never hold raw.
            self.audit.write(**base, decision="error", reason=type(exc).__name__)
            raise
        counts: dict[str, int] = {}
        if not rp.see_pii:
            result = redact(result, counts)
        self.audit.write(**base, decision="allow", redactions=counts)
        return result

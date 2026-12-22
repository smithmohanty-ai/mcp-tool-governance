"""MCP server exposing document tools through the governance layer.

The caller's role comes from MCP_ROLE here to keep the demo self-contained.
In production it should come from the authenticated identity on the
connection (for example an OAuth token claim), never from the model.
"""

from __future__ import annotations

import os
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import corpus
from .governance import AuditLog, Governor, Policy, PolicyDenied

DEFAULT_POLICY = Path(__file__).with_name("policy.json")


def build_server(role: str, policy_path: str | Path = DEFAULT_POLICY,
                 audit_path: str | Path | None = None,
                 audit_key: bytes | None = None) -> tuple[MCPServer, Governor]:
    gov = Governor(Policy.load(policy_path), AuditLog(audit_path, key=audit_key))

    def governed(tool, args, fn, **kw):
        # Expected refusals go back to the client as tool errors with a safe message.
        try:
            return gov.call(role, tool, args, fn, **kw)
        except (PolicyDenied, LookupError) as exc:
            raise ToolError(str(exc)) from exc

    server = MCPServer(
        "governed-documents",
        instructions="Enterprise document tools. Access depends on the caller's role; "
                     "PII is redacted unless the role is cleared for it.",
    )

    @server.tool()
    def list_collections() -> list[dict]:
        """List the document collections this caller can read."""
        return governed("list_collections", {}, corpus.list_collections)

    @server.tool()
    def search_documents(query: str, collection: str | None = None, limit: int = 5) -> list[dict]:
        """Keyword search over documents the caller can read. Returns id, collection, title and score."""
        args = {"query": query, "collection": collection, "limit": limit}
        return governed("search_documents", args, corpus.search_documents,
                        collection_of=lambda a: a.get("collection"))

    @server.tool()
    def get_document(doc_id: str) -> dict:
        """Fetch one document by id. PII is redacted unless the caller is cleared for it."""
        return governed("get_document", {"doc_id": doc_id}, corpus.get_document)

    return server, gov


def main() -> None:
    role = os.environ.get("MCP_ROLE", "analyst")
    key = os.environ.get("MCP_AUDIT_KEY")  # from a secret store; unset means a random key per run
    server, _ = build_server(role, os.environ.get("MCP_POLICY", DEFAULT_POLICY),
                             os.environ.get("MCP_AUDIT_LOG", "audit.jsonl"),
                             key.encode() if key else None)
    server.run("stdio")


if __name__ == "__main__":
    main()

# mcp-tool-governance

An MCP server for enterprise document tools. Between the agent and the content store sits a policy layer, the part a security review asks about before anything reaches production:

- Each role gets an explicit list of tools, and anything not listed is denied. An auditor can search but can't open documents.
- Search never returns titles from collections the role can't read. Asking for a forbidden document returns the same "not found" as a missing one, so IDs can't be probed.
- SSNs, emails, phone numbers and account numbers are redacted from results unless the role is cleared to see them.
- Result counts are capped per role on the server, whatever limit the model asks for.
- Every call is audited, whether allowed, denied or failed. Arguments are stored as a keyed hash (HMAC), so the log doesn't leak queries and guessable values like document ids can't be recovered by hashing every candidate.

Built on the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) v2 (`MCPServer`).

## Why a separate layer

The model chooses which tool to call and with what arguments, so none of these controls can live in the prompt. They live in `governance.py`, which knows nothing about MCP. The transport (`server.py`) is a thin wrapper, so the same policy can sit in front of A2A or a REST API.

```
agent ──MCP──► server.py ──► Governor.call ──► allowlist ─► collection check ─► cap ─► tool ─► redact ─► audit
                                     └──────────── deny ──────────────────────────────────────────► audit
```

## Quick start

```bash
pip install -e ".[dev]"
pytest

# run over stdio as a given role
MCP_ROLE=analyst mcp-governed-docs
```

Claude Code (or any MCP client) config:

```json
{
  "mcpServers": {
    "governed-docs": {
      "command": "mcp-governed-docs",
      "env": { "MCP_ROLE": "analyst", "MCP_AUDIT_LOG": "audit.jsonl" }
    }
  }
}
```

`MCP_ROLE` keeps the demo self-contained. In production the role must come from the authenticated identity on the connection (for example an OAuth token claim), never from anything the model controls.

## Policy

`src/mcp_tool_governance/policy.json`:

| role | tools | collections | PII | max results |
|---|---|---|---|---|
| analyst | list, search, get | finance, legal | redacted | 5 |
| hr_partner | list, search, get | hr | visible | 5 |
| auditor | list, search | all | redacted | 20 |

## What the tests prove

- unknown roles and tools outside the allowlist are denied and audited
- search results never include forbidden collections
- forbidden documents return "not found"
- PII is redacted for uncleared roles and visible for cleared ones
- the server caps `limit` even when the model asks for 500, and a negative `limit` can't get around the cap
- audit records store a keyed hash of the arguments, the query text never appears in them, and the hash differs from a plain SHA-256 of the same arguments
- end to end through `MCPServer`: tools listed, redacted result returned, refusal raised as a tool error

All documents in `corpus.py` are synthetic.

## License

MIT

## Docs

- [docs/overview.md](docs/overview.md): one call from start to finish, the roles, and edge cases. Also as a [PDF](docs/mcp-tool-governance-overview.pdf) and [slides](docs/mcp-tool-governance-overview.pptx).
- [docs/running-it.md](docs/running-it.md): what it takes to run this against a real document store.
- [src/mcp_tool_governance/README.md](src/mcp_tool_governance/README.md): module by module. [tests/README.md](tests/README.md): what each test checks.

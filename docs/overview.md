# mcp-tool-governance: how it works

An agent calls document tools over MCP. Each call passes through a policy layer before the tool runs and again
on the way out: the role must be allowed the tool and the collection, result counts are capped, PII is redacted
for roles without clearance, and every call is written to an audit log. The policy layer has no MCP imports, so
the same rules can sit in front of another transport.

Also available as a [PDF](mcp-tool-governance-overview.pdf) and [slides](mcp-tool-governance-overview.pptx).
What it takes to run this against a real document store is in [running-it.md](running-it.md).

## One call, start to finish

```mermaid
sequenceDiagram
  autonumber
  participant A as Agent (MCP client)
  participant S as server.py (MCPServer)
  participant G as Governor (governance.py)
  participant T as Tool (corpus.py)
  participant L as Audit log
  A->>S: call get_document(doc_id)
  S->>G: governed(role, tool, args)
  G->>G: role known? tool in allowlist? collection readable? cap limit
  alt denied
    G->>L: decision: deny, reason
    G-->>S: PolicyDenied
    S-->>A: tool error with the reason
  else allowed
    G->>T: run with allowed() check
    T-->>G: result
    G->>G: redact PII unless role is cleared
    G->>L: decision: allow, redaction counts
    G-->>S: result
    S-->>A: result
  end
```

## Roles in `policy.json`

| Role | Tools | Collections | PII | Max results |
|---|---|---|---|---|
| analyst | list, search, get | finance, legal | redacted | 5 |
| hr_partner | list, search, get | hr | visible | 5 |
| auditor | list, search | all | redacted | 20 |

A role that isn't listed gets nothing. A tool that isn't in a role's list is denied.

## Behaviour worth knowing

| Case | What happens |
|---|---|
| Search across collections | Results from collections the role can't read are dropped before they leave the tool, titles included |
| `get_document` on a forbidden ID | Returns "not found", the same as a missing ID, so a role can't probe which IDs exist |
| `limit: 500` from the model | Cut to the role's maximum on the server |
| `limit: -1` from the model | Raised to 0, so a negative slice bound can't return nearly every hit |
| Denied call | Raised to the client as a tool error with the reason, and written to the audit log as `deny` |
| Tool failure | Written to the audit log as `error` with the exception type |
| Audit record | Timestamp, role, tool, a 16-character SHA-256 of the arguments, decision, and redaction counts. Query text is never stored |

## Modules

Module notes: [src/mcp_tool_governance/README.md](../src/mcp_tool_governance/README.md). Tests:
[tests/README.md](../tests/README.md).

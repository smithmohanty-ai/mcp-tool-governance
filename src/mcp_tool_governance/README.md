# mcp_tool_governance package

| Module | Main entry points | Notes |
|---|---|---|
| `governance.py` | `Policy`, `RolePolicy`, `Governor.call`, `AuditLog`, `redact`, `PolicyDenied` | No MCP imports. `Governor.call` checks role, tool, collection and limit, runs the tool, redacts unless the role has `see_pii`, and writes one audit record for allow, deny or error |
| `server.py` | `build_server(role, policy_path, audit_path)`, `main()` | Defines `list_collections`, `search_documents` and `get_document` on `MCPServer` (MCP Python SDK v2). Each tool goes through `governed()`, which turns policy refusals and missing documents into MCP tool errors |
| `corpus.py` | `list_collections`, `search_documents`, `get_document` | Five synthetic documents in finance, hr and legal. Each function takes an `allowed(collection)` callback from the policy |
| `policy.json` | n/a | Roles: analyst, hr_partner, auditor. See [docs/overview.md](../../docs/overview.md) |

Environment for `main()`: `MCP_ROLE` (default `analyst`), `MCP_POLICY`, `MCP_AUDIT_LOG` (default `audit.jsonl`),
`MCP_AUDIT_KEY` (HMAC key for argument hashes in the audit log; unset means a random key per run, so records
match within a run but not across runs).

To add a tool: write the function with an `allowed` parameter, register it in `server.py` through `governed()`,
list it for the roles that may use it in `policy.json`, and add an allowed and a denied test.

# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this is
An MCP server (MCP Python SDK v2, `MCPServer`) exposing document tools through a transport-independent governance layer: role allowlists, collection access, result caps, PII redaction, audit log.

## Layout
- `src/mcp_tool_governance/governance.py` Policy, Governor, redaction, AuditLog. No MCP imports here.
- `src/mcp_tool_governance/server.py` MCP tools; each one goes through `governed(...)`
- `src/mcp_tool_governance/corpus.py` synthetic document store
- `src/mcp_tool_governance/policy.json` role policy

## Commands
- Tests: `pytest`
- Run: `MCP_ROLE=analyst PYTHONPATH=src python -m mcp_tool_governance.server`

## Rules
- Every new tool must call `governed(...)` and get a test for both an allowed and a denied role.
- Deny by default. A role gets a tool only by listing it in policy.json.
- Forbidden documents must be indistinguishable from missing ones.
- Never log raw arguments or unredacted results to the audit log.
- In code and docs, the role comes from authenticated identity in production, not from the model.
- Synthetic data only.

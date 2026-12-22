# Running it against a real document store

Today the server runs over stdio against five synthetic documents, and the caller's role comes from the
`MCP_ROLE` environment variable. That proves the policy layer. Real use needs the following.

## Needed before real documents

| # | Gap | Why | Approach |
|---|---|---|---|
| 1 | Role from authenticated identity | Anyone who can set `MCP_ROLE` picks their own role | Take the role from the authenticated connection, for example a claim in an OAuth token. `MCPServer` accepts a token verifier and auth settings; map the verified claim to a role and pass it to `governed()` |
| 2 | A real content store | `corpus.py` holds five made-up documents | Replace the three functions with calls to your store, keeping their signatures. Also filter by collection in the store's own query, so the store enforces access too |
| 3 | A durable audit sink | The log is a local JSONL file, and without `MCP_AUDIT_KEY` the argument hashes change every run | Write to an append-only store or your SIEM, and alert on bursts of `deny`. Set `MCP_AUDIT_KEY` from your secret store so the same call hashes the same way across restarts; rotate it on your secret schedule |
| 4 | Remote transport | stdio only serves a local client | Run `server.run("streamable-http")` behind TLS and your gateway |
| 5 | Wider redaction | Regex covers SSNs, emails, phone numbers and account numbers | Add a PII detection service, with rules per collection |
| 6 | Policy changes under review | `policy.json` is a file anyone with repo access can edit | Change it by pull request only, with an allowed and a denied test per role, and record the policy version in each audit record |
| 7 | Limits and timeouts | A busy agent can call without limit | Rate limits per role, and timeouts with retries on store calls |

## How to check it works

1. `pytest` passes: every tool has a test for an allowed and a denied role.
2. With a token for each role, a client sees only that role's tools and collections.
3. A forbidden document and a missing one return the same response.
4. The audit store shows one record per call, with no query text in it.

## Choices to make

- Which identity provider issues the tokens, and which claim carries the role.
- Which collections each role may read, and who approves changes to that.
- Where audit records go, and how long they are kept.

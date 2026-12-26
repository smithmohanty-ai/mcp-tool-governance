# Tests

`pytest` runs `test_governance.py` (18 test cases, counting the parametrized ones). The last one goes end to end through `MCPServer`.

| Test | Checks |
|---|---|
| `test_unknown_tool_for_role_is_denied_and_audited` | An auditor can't call `get_document`; the deny is logged |
| `test_unknown_role_is_denied` | A role missing from the policy gets nothing |
| `test_list_collections_shows_only_readable_collections` | Each role lists only the collections its policy grants; the auditor's `*` lists all three |
| `test_search_never_returns_titles_from_unreadable_collections` | An analyst's search shows only finance and legal |
| `test_explicit_collection_outside_policy_is_denied` | Asking an analyst search for `hr` is refused |
| `test_get_document_outside_policy_looks_like_not_found` | A forbidden document returns "not found" |
| `test_pii_redacted_for_uncleared_role` | Account and phone numbers are redacted for an analyst, and counted in the audit record |
| `test_pii_visible_for_cleared_role` | An HR partner sees the SSN |
| `test_limit_is_capped_by_policy` | `limit: 500` arrives at the tool as 5 |
| `test_non_positive_limit_cannot_bypass_the_cap` | A limit of 0 or below returns nothing instead of acting as a negative slice |
| `test_audit_log_hashes_arguments` | The audit file holds a hash of the arguments and no query text |
| `test_audit_digest_is_keyed_so_guessable_arguments_cannot_be_reversed` | The argument hash is an HMAC: it differs from a plain SHA-256, differs between keys, and matches for the same key |
| `test_mcp_server_end_to_end` | Three tools listed; a redacted result returned; a refusal raised as a tool error; the audit shows allow then deny |
| `test_error_audit_record_does_not_echo_raw_arguments` | A tool error is logged by exception type only, without the doc id |

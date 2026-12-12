# SaMPO 1.2.2 — Structural Integrity & Explainability

## Added
- Shared evidence validation for IDs, claims, sources, statuses, origins and nested merged records.
- Exact identity deduplication with provenance-preserving merge maps and reference remapping.
- Legacy state migration diagnostics and deterministic `migrate-state` CLI support.
- Strict 1.2.2 state validation for metadata, findings, role coverage and references.
- Deterministic routing trace output for all twelve personas with stable reason codes.
- Sanitized CLI diagnostics and offline bundled JSON Schema validation.
- Risk-based unit, negative, migration and CLI subprocess coverage.

## Compatibility
- Preserved 1.0.0, 1.1.0, 1.1.2, 1.2.0 and 1.2.1 historical readability.
- Historical states remain readable without retroactively adding personas or evidence.
- Strict export requires 1.2.2 validation; historical readability does not imply strict integrity.
- Preserved the existing `route`, `deduplicate`, `validate-run` and `validate-state` Python APIs.

## Limits
- Semantic accuracy, relevance, privacy compliance and security assurance remain model-level checks.
- Live installed-skill behavioral acceptance requires separate host execution with user approval.

# SaMPO 1.3.0 RC1 — Lean Orchestration & Lean Output

- Adaptive processing depth and independent output detail.
- Progressive reference loading, shared evidence and early exit after complete review.
- Preserve mandatory safeguards and strict 1.2.2 state contract.
- Resolve role scope independently of depth and output. Specify cycle evidence, safe reuse and invalidation.
- Add contract tests and a live acceptance matrix. The [QA results](README.md#15-quality-assurance-for-130) cover 61 automated tests and 49 behavioral requirements across 47 live runs.

# SaMPO 1.2.2 — Structural Integrity & Explainability

## Third corrective iteration
- Isolate mutable dictionary/list graph aliases before evidence-reference remapping so shared extension objects retain their original values.
- Add cross-entry malformed-evidence and full routed merge/remap/TAS/export/import equality regressions.
- Return `SCHEMA_VALIDATION_FAILED` for `validate-run` CLI schema failures and preserve logical/dependency distinctions.
- Accept frozenset routing selectors in standalone trace validation and document canonical nonselective domain semantics.

## Second corrective iteration
- Bind evidence remapping to preserved `merged_records` ownership; reject unrelated active targets, unowned IDs, conflicting transitive mappings, cycles and dangling references.
- Reject duplicate JSON object keys at CLI input and leave failed remaps unchanged.
- Separate schema, logical, unknown-version and unavailable-validation CLI diagnostics; make failed current-version migration flags accurate.
- Restore the basic list-returning route API without `jsonschema`, support set inputs deterministically, and reject impossible routing traces.
- Add isolated regressions for cross-entry evidence IDs, duplicate findings, hypotheses, state references and full twelve-role synthetic TAS export/import.

## Corrective iteration
- Restore legacy finding readability under the historical 1.0.0–1.2.1 state contract; keep strict 1.2.2 requirements version-specific.
- Gate migration on valid source and target contracts, preserving historical content and refusing to fabricate missing role coverage.
- Report historical compatibility, strict-current validation, and unavailable checks distinctly; reject malformed strict dates.
- Harden evidence reference remapping, routing trace consistency, malformed status handling, and offline schema validation.
- Preserve package-style Python imports and the public `validate_run` schema-exception behavior.
- Extend regression verification to migration, CLI failures, API compatibility, and exhaustive routing subsets. This is a release candidate; live installed-skill acceptance remains NOT RUN.

## Added
- Shared evidence validation for IDs, claims, sources, statuses, origins and nested merged records.
- Exact identity deduplication with provenance-preserving merge maps and reference remapping.
- Legacy state migration diagnostics and deterministic `migrate-state` CLI support.
- Strict 1.2.2 state validation for metadata, findings, role coverage and references.
- Deterministic routing trace output for all twelve personas with stable reason codes.
- Sanitized CLI diagnostics and offline bundled JSON Schema validation.
- Risk-based unit, negative, migration and CLI subprocess coverage.
- Preserved historical state schema and explicitly separated compatibility from strict current validation.
- Offline shared evidence/finding schema definitions used by both run and state validators.
- Complete target validation before migration; invalid migration inputs fail without echoing user data.
- Strict routing trace consistency checks, robust remapping of known reference collections, and an end-to-end synthetic structural flow.

## Compatibility
- Preserved 1.0.0, 1.1.0, 1.1.2, 1.2.0 and 1.2.1 historical readability.
- Historical states remain readable without retroactively adding personas or evidence.
- Strict export requires 1.2.2 validation; historical readability does not imply strict integrity.
- Preserved the existing `route`, `deduplicate`, `validate-run` and `validate-state` Python APIs.
- Preserved package-style imports and `validate_run` JSON Schema exception behavior.

## Limits
- Semantic accuracy, relevance, privacy compliance and security assurance remain model-level checks.
- Live installed-skill behavioral acceptance requires separate host execution with user approval.
- Historical state API success indicates historical compatibility only; only `validation_level: strict_current` indicates complete 1.2.2 checks.

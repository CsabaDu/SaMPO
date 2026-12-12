# Independent Review Findings Resolution

**Disposition:** All findings are addressed in the local corrected candidate; no finding is intentionally deferred. The candidate still requires independent re-review and live installed-skill acceptance. Finding descriptions below are concise paraphrases of the review cases; tests and commits identify the implemented response.

| Finding | Resolution | Corrective evidence | Verification |
|---|---|---|---|
| H1 — Historical findings were rejected under current requirements | **RESOLVED** | `169109b`, `a6f96fc`; historical schema separated from the strict 1.2.2 schema | `test_historical_findings_use_their_legacy_contracts`, `test_state_cli_reports_validation_level_actually_performed`; historical schema equals the 1.2.1 baseline |
| H2 — Migration could bypass source-version persona restrictions or report invalid migration as successful | **RESOLVED** | `169109b`; validate source contract before migration and full target contract after; do not fabricate missing role coverage | `test_migration_rejects_source_that_violates_historical_persona_contract`, `test_migration_does_not_invent_no_findings_coverage`, `test_invalid_migration_cli_fails_without_echoing_input`, `test_migration_validates_target_and_is_idempotent` |
| H3 — Validation could claim strict assurance when required validation was incomplete or unavailable | **RESOLVED** | `169109b`; distinguish historical compatibility, strict-current validation, and unavailable validation | `test_state_cli_reports_validation_level_actually_performed`, `test_current_state_cli_reports_strict_validation_only_when_complete`, `test_validation_cli_reports_missing_dependency_without_assurance` |
| H4 — Public Python package import regression | **RESOLVED** | `2e9a47b` (preserved); package-relative imports work without putting `scripts` on `sys.path` | `test_package_import_without_scripts_on_path`; `test_validate_run_preserves_schema_exception_api` |
| M1 — Evidence reference remapping could redirect active IDs, cycle, or leave invalid/dangling targets | **RESOLVED** | `169109b`, `9ded535`; validate complete mapping before rewriting supported reference fields | `test_remap_cycles_and_dangling_targets`, including transitive malformed target coverage |
| M2 — Malformed evidence status types could raise an uncaught `TypeError` | **RESOLVED** | `169109b`; reject malformed status values through validation errors | `test_invalid_status_type_is_reported_without_type_error` |
| M3 — Strict state validation accepted malformed/noncanonical dates | **RESOLVED** | `169109b`, `83d5654`; require strict current-version date validation | `test_current_state_cli_reports_strict_validation_only_when_complete` rejects both `2026-02-30` and `2026-1-2`; rejected-revision reproduction had returned success for the padded date |
| M4 — Routing traces could disagree with executed decisions or contain inconsistent role decisions | **RESOLVED** | `169109b`; deterministic reason codes and trace validation match actually applied rules | `test_routing_detail_complete_deterministic`, `test_routing_multiple_reasons_manual_and_bo_sec`, `test_routing_result_rejects_duplicate_and_inconsistent_decisions`, exhaustive 8,190-subset routing test |
| L1 — Deduplication/remapping could mutate input or lose provenance and nested extension data | **RESOLVED** | `169109b`; preserve provenance, nested records, unknown extension values, and input immutability | `test_no_mutation_nested_provenance_and_remap` |
| L2 — Routing output could report ignored inputs as if they affected non-selective routing | **RESOLVED** | `169109b`; omit inapplicable inputs from the trace and record context-only decisions accurately | `test_routing_detail_complete_deterministic` |

## Commit trace

- `169109b` — core historical, migration, validation-assurance, remapping, routing-trace, status and provenance corrections.
- `a6f96fc` — make the strict state schema current-version-only.
- `a2f7fe9` — persist exhaustive routing verification.
- `9ded535` — add transitive malformed-remap regression.
- `83d5654` — add strict date-format regression.
- `9134405` — document the corrective release-candidate changes.
- `2e9a47b` — previously verified Python package-import correction retained as the branch base for this corrective iteration.

## Deferred or blocked findings

None of the ten independent-review findings are deferred or blocked. Separate release gates remain **NOT RUN**: independent re-review of this candidate and live installed-skill behavioral acceptance. Automated tests and static instruction checks do not substitute for either gate.

## Corrected candidate verification

- Packaged source commit: `9134405f8822782e33b063ffd300ed5641c11ead`
- Package-to-source comparison: all 21 archive files match that commit.
- Fresh extraction: complete automated suite passed, 32/32 tests.
- ZIP SHA-256: `80eb04cf69e03c1a2b293f11adb8018905a0624e44a2a3fa41450694929fdab3`
- Live installed-skill acceptance: **NOT RUN**.

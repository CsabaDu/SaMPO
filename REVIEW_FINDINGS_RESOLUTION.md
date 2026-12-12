# SaMPO 1.2.2 — Review Findings Resolution

## Review basis and disposition

The latest independent corrective re-review report was not available in the checkout, GitHub branches, issues, pull requests, or discussions during this iteration. This traceability matrix preserves the required original IDs and severities and uses concise descriptions from the prior repository resolution report plus the second-corrective-iteration instructions. Descriptions are therefore paraphrases, not quotations from the missing re-review. No finding has been renumbered or dropped. Request the original report before treating these paraphrases as its authoritative wording.

The re-review described six original findings as resolved and four as partially resolved, plus N1–N5 (with two overlaps). This iteration addresses the remaining demonstrated defects and test gaps represented in the instructions. Automated results below are actual; they do not establish live or semantic behavior.

## Original findings H1–H4, M1–M4 and L1–L2

| ID / severity | Original finding description (paraphrase) | Reproduction / evidence | Correction and source | Commit | Regression / actual result | Residual risk / disposition |
|---|---|---|---|---|---|---|
| H1 — High | Historical findings readable under the legacy state contract were rejected by current requirements. | Historical fixture states for versions 1.0.0, 1.1.0, 1.1.2, 1.2.0 and 1.2.1; historical schema equality against the baseline. | Preserve and use the version-specific historical schema; `validate_state`. | `169109b` (preserved) | `test_historical_findings_use_their_legacy_contracts`; baseline schema equality passed. | Host-level import/export behavior remains untested. **RESOLVED** |
| H2 — High | Migration did not reliably enforce historical source contracts and strict target integrity. | Historical persona bypass and incomplete target migration reproduced on the previously reviewed candidate. | Validate source before migration and full target after; `migrate_state`. | `169109b` (preserved); `6a28075` | `test_migration_rejects_source_that_violates_historical_persona_contract`, `test_migration_does_not_invent_no_findings_coverage`, `test_migration_validates_target_and_is_idempotent`, `test_current_migration_source_flags_match_validation_result`; passed. | Independent review still needed. **RESOLVED** |
| H3 — High | Validation assurance could be overstated when checks failed or were unavailable. | Historical/current/unavailable cases reproduced; final CLI outcomes checked by level and error code. | Separate assurance levels and diagnostics; `main`, `validate_state`. | `169109b` (preserved); `6a28075` | `test_state_cli_reports_validation_level_actually_performed`, `test_state_cli_distinguishes_schema_logical_unknown_and_unavailable`; passed. | Structural validation is not factual, semantic, privacy or security assurance. **RESOLVED** |
| H4 — High | Public Python package import failed. | Preserved independently verified package-import fix. | Keep package-relative and direct-script imports. | `2e9a47b` (preserved) | `test_package_import_without_scripts_on_path`; passed in prior and final full suites. | No known code residual. **RESOLVED** |
| M1 — Medium | Invalid migration succeeded and echoed input. | Invalid version plus sentinel reproduced on the prior candidate. | Gate migration validation and return no migrated candidate on source failure. | `169109b` (preserved) | `test_invalid_migration_cli_fails_without_echoing_input`, `test_migration_rejects_source_that_violates_historical_persona_contract`; passed. | Structural migration is not semantic migration review. **RESOLVED** |
| M2 — Medium | Remapping silently changed evidence attribution. | Contradictory active destination and transitive/ambiguous ownership reproduced before Gate A. | Provenance-owned mapping validation, duplicate-key rejection, and transactional remapping. | `fdf1e16`; alias isolation in `a2afe87` | `test_remap_requires_merge_provenance_ownership`, `test_remap_transitive_ownership_and_conflicts`, `test_remap_all_supported_collections_is_transactional`, `test_shared_extension_dictionary_is_detached_by_remap`; passed. | Python structural ownership cannot establish source truth. **RESOLVED with N1** |
| M3 — Medium | Negative and integration coverage was incomplete. | Third review identified missing cross-entry malformed evidence and complete merge/remap/TAS roundtrip assertions. | Add a malformed-evidence matrix across entry points and a full routed merge/remap/export/import/equality test. | `a034033` | `test_malformed_evidence_matrix_reaches_all_strict_entry_points`, `test_complete_routed_merge_remap_tas_import_export_roundtrip`; passed. | Synthetic TAS remains not live behavior. **RESOLVED** |
| M4 — Medium | Noncanonical dates and malformed status types were not rejected consistently. | Padded/impossible dates and list-valued status reproduced. | Canonical strict date validation and stable invalid-status handling. | `83d5654` (preserved) | `test_current_state_cli_reports_strict_validation_only_when_complete`, `test_invalid_status_type_is_reported_without_type_error`; passed. | Strict structural date checks only. **RESOLVED** |
| L1 — Low | Trace schema and generated routing decisions diverged. | Third review reproduced empty/manual/selective, wrong domain, wrong reason and standalone consistency cases. | Shared routing-decision generation/validation and explicit trace checks. | `6a28075`; `ba8d914`; `c76ac7a` | `test_routing_result_rejects_unproducible_traces`, `test_routing_trace_normalizes_domains_and_accepts_frozenset_selectors`, exhaustive routing; passed. | Domain classification remains model-level. **RESOLVED for original cases** |
| L2 — Low | Schema/role/routing rules were duplicated, creating inconsistency risk. | Duplicated role enums, schema validator setup, and mirrored routing reason computation confirmed by source inspection. | Single configured routing table and shared role schema; shared offline schema-loader; one routing-decision function used by generator and validator. | `ba8d914` | `test_role_schema_and_configuration_share_all_personas`, `test_bundled_schema_references_resolve_without_network`, 8,190 routing subsets; passed. | JSON Schema artifacts and configuration remain separate data files, linked through shared refs/config load. **RESOLVED** |

## Additional findings N1–N5

| ID | Finding description | Reproduction / evidence | Correction and source | Commit | Regression / actual result | Residual risk / disposition |
|---|---|---|---|---|---|---|
| N1 | Active target existence alone does not justify remapping; preserve retired-ID ownership. | Exact summarized case reproduced: A contains merged B, C is unrelated active evidence, and B→C was accepted. Duplicate JSON mapping B→A/B→C was also accepted. | Validate ownership and resolved endpoints against all nested provenance; reject duplicate JSON keys before conversion; rollback changes on any error. | `fdf1e16` | `test_remap_requires_merge_provenance_ownership`, `test_remap_transitive_ownership_and_conflicts`, `test_cli_rejects_duplicate_json_mapping_keys`, `test_remap_all_supported_collections_is_transactional`; passed. Explicit N1 control and strict export with retired B reference rejected; valid B→A and C→B→A passed. | Exact external review reproduction details were unavailable; the mandatory summarized reproduction was executed. **RESOLVED** |
| N2 | Invalid current-version migration incorrectly set `source_validated: true`. | Before correction, invalid 1.2.2 input returned `target_invalid` while claiming source validation. | Report `source_invalid`, source false and target false when current strict validation fails; `migrate_state`. | `6a28075` | `test_current_migration_source_flags_match_validation_result`; current-valid and current-invalid paths passed. Historical migration cases remain in full suite. | None identified in tested branches. **RESOLVED** |
| N3 | Validation CLI conflated schema and logical failures and classified unknown versions as historical compatibility. | Before correction, state and run schema/logical failures could converge on generic codes; unknown versions had historical assurance labels. | Explicit state and run version gates and sanitized codes `SCHEMA_VALIDATION_FAILED`, `LOGICAL_VALIDATION_FAILED`, `UNKNOWN_VERSION`, `VALIDATION_DEPENDENCY_MISSING`; `main`, `_validation_diagnostic_code`. | `6a28075`; `c76ac7a` | `test_state_cli_distinguishes_schema_logical_unknown_and_unavailable`, `test_validate_run_cli_schema_logical_and_dependency_diagnostics`; schema, logical, success and unavailable cases pass. | Python `validate_run` exceptions and logical return shape remain unchanged. **RESOLVED** |
| N4 | Basic list-returning routing depended on `jsonschema` and rejected baseline-supported set inputs. | Under `python -S`, manual set routing failed on list-only validation; selective set input likewise failed. | Shared `_routing_plan` accepts list, tuple, set, frozenset and produces deterministic role order; `route` bypasses optional detailed schema validation. | `6a28075` | `test_basic_route_api_accepts_sets_without_jsonschema`; basic route passes under `-S`; detailed trace honestly reports missing dependency. **RESOLVED** |
| N5 | Trace validator accepted independently supplied decisions impossible under actual mode rules. | Empty manual/selective trace and nonselective trace carrying ignored domains were accepted before correction. | Check nonselective domains, nonempty selectors, domain matches, selection and reason codes against mode rules; normalize domain/selector order and accept frozensets. | `6a28075`; consolidation in `ba8d914`; `c76ac7a` | `test_routing_result_rejects_unproducible_traces`, `test_routing_trace_normalizes_domains_and_accepts_frozenset_selectors`; 8,190 subsets pass. | Domain classification remains model-level. **RESOLVED with L1** |

## Third-review finding F1

| ID | Finding description | Reproduction / evidence | Correction and source | Commit | Regression / actual result | Residual risk / disposition |
|---|---|---|---|---|---|---|
| F1 — Medium | Shared mutable Python dictionaries caused remapping to alter an unrelated extension that shared a finding object. | Exact reproduction observed input `['B']`, returned extension `['A']`, strict validation true. JSON-detached control preserved B. | Detach mutable dictionary/list/tuple/set graphs before remapping, while returning copied original on failure. Only supported collection items receive `evidence_ids` writes. | `a2afe87` | `test_shared_extension_dictionary_is_detached_by_remap`; input stayed unchanged, supported finding remapped to A, extension remained B, strict validation passed. | No semantic ownership beyond preserved provenance. **RESOLVED** |

## Overlap mapping

- **N1 overlaps the residual portion of original M2:** both concern evidence attribution/remapping based on preserved provenance. They are tracked separately above without substituting identifiers.
- **N5 overlaps original L1:** both concern routing trace/schema and generated-decision consistency.
- N2 is related to H2 migration integrity; N3 is related to H3 validation assurance; N4 is related to H4 API compatibility. These links do not replace the original findings.

## Gate results

- **Gate A — PASS:** provenance ownership, cycle/dangling/ambiguity, transitive mapping and supported collections pass. Shared mutable aliases are isolated; exact F1 reproduction, strict validation and input immutability pass.
- **Gate B — PASS:** N2–N5 reproductions pass as corrected. `validate-run` schema, logical, success and unavailable CLI diagnostics are distinct; 8,190 routing subsets remain covered.
- **Gate C — PASS:** Cross-entry malformed evidence, complete routed merge/remap/TAS/export/import/equality and frozenset routing regressions pass. Full suite: 52 tests after these additions, with all 47 pre-existing tests retained.
- Compilation, JSON asset parsing, `git diff --check`, and historical schema comparison to baseline passed.
- Simulated TAS roundtrip is an automated structural fixture only.
- Authoritative third-review identifiers, overlaps and reproductions are reconciled against the supplied third report.
- Live installed-skill behavioral acceptance: **NOT RUN**.

## Candidate package verification

- Packaged source: `ba8d914ae53ddfcc14796ff59497062ba83ab7ec`.
- Package: `skill_SaMPO_1_2_2_second-corrective.zip`.
- All 21 archive files were verified byte-for-byte against the source commit.
- Fresh extraction test run: 47 tests passed.
- SHA-256: `3e36bd46af6fc09374d1d138f1bd29065057f5eb40312b4d7dd6aa75d1a0c63c`.
- The existing rejected archive was not overwritten; no delivery artifact was published.

## Third corrective source

- Corrective source: `13c68cc5de48d1915a5a02fd4df868181d1c292f`.
- Candidate filename: `skill_SaMPO_1_2_2_third-corrective.zip`.
- Package-to-source correspondence: 21/21 files identical.
- Clean extraction: 52/52 tests passed.
- SHA-256: `29b465126080b8e6df4b4de87b6b75afeb9cf0a70e506353cdfa439169a64cba`.

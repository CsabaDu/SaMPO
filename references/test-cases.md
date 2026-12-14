# Synthetic acceptance cases (manual behavioral checks)
1. Same outage report forwarded twice plus independent confirmation: one claim, three pointers, two independent origins. A second outage on another date remains distinct.
2. PM favors fast launch; SA identifies mandatory security failure; SM reports insufficient capacity. Preserve disagreement; launch option ineligible until mandatory security condition passes. Do not average away failure.
3. Manual SA-only review: no business or staffing scores; flag missing roles.
4. Missing cost data: mark unknown, not zero; no invented ROI.
5. Persistent state with old resolved incident: preserve history, mark superseded after new evidence; no automatic external storage.
6. Sensitive authentication data in source: do not reproduce; use sanitized abstraction and request scoped confirmation if necessary.
These are acceptance specifications, not evidence of executed model tests.

7. Infrastructure-only review: activate IS for hosting, physical resource use, sustainability and infrastructure costs; refer business value and ROI to PM/PO. Unknown energy or cost data remains N/A.
8. Full routing activates all twelve roles including IS; manual IS-only routing respects scope and mandatory gates.
9. Import a valid 1.0.0 state without IS; preserve historical roles. Export a new state as 1.2.2 only after strict current validation; otherwise retain the historical state as review material.

10. Hungarian request with English sources: use Hungarian narrative and labels; retain established terms such as Scrum Master and Definition of Ready without translation.
11. English request after a Hungarian exchange: use English consistently. An explicit request for German output overrides the request language. Preserve verbatim evidence and schema keys.

## Privacy fallback checks
- Primary policy available: apply it and do not substitute the fallback.
- Primary policy unavailable: load DSK3 v1.3 before retrieval.
- Partial policy: preserve known restrictions and apply fallback to gaps.
- Unclear sensitive input: sanitize or request scoped confirmation; never expose credentials.
- Full routing and state export: verify privacy applies to every role and output.

12. Strategic market opportunity: BO assesses high-level value and context without technical prescriptions; PM retains product focus.
13. Material vulnerability with insufficient capacity: SEC identifies necessary controls and residual risk without cost or capacity judgments; SM assesses capacity; synthesis does not waive mandatory security constraints.
14. Manual BO/SEC selection and full twelve-role routing; excluded SEC does not waive mandatory checks. Historical states retain original roles; new states accept BO and SEC.

## Structural regression coverage
The automated suite also checks:
- Merge-provenance ownership: B→A succeeds when B is nested under A; B→unrelated C, unowned mappings, ambiguous ownership, cycles and dangling endpoints fail without mutating input. Consistent C→B→A chains succeed. Duplicate JSON object keys fail before remapping.
- Supported `evidence_ids` references in findings, challenges, alternatives and open questions; unknown extension fields remain unchanged.
- Strict date format and separate historical, strict-current, unknown-version, schema-failure, logical-failure and unavailable-dependency outcomes.
- Schema-valid hypotheses without evidence, duplicate finding/evidence identifiers, and dangling evidence/finding references.
- Deterministic routing and trace integrity, including nonselective domain handling and all 8,190 nonempty selective/manual subsets.
- A fixed synthetic TAS fixture routed to all twelve personas and serialized/imported with complete state equality and preserved references.
- Exact shared-dictionary alias controls keep extension `evidence_ids` unchanged while only supported findings and review collections are remapped.
- Parameterized malformed-evidence matrices cover deduplicate, validate-run and strict validate-state entry points.
- Complete merge → remap across every supported reference collection → validate-run → strict export → JSON import → equality → validate-state integration.
- `validate-run` CLI schema, logical, successful and unavailable-dependency diagnostics are isolated and preserve the Python exception contract.

These are structural regression fixtures, not proof of semantic correctness or live behavioral acceptance.

See [1.3.0 Lean cases](lean-acceptance.md) for additional host scenarios.

## Separate host behavioral acceptance (NOT executable by this repository suite)
This gate requires installing the candidate skill in a fresh host session with explicit user approval. Record for every case: prompt, actual output, reviewer, criterion, result (PASS/FAIL/NOT RUN), and any separate review model.

Execute fresh-session checks for:
- selective, full, manual and context routing;
- routing trace completeness and deterministic explanations;
- BO strategic/high-level business findings with no technical prescriptions;
- SEC technical security findings independent of capacity, budget and cost;
- unverified claims, synthetic vulnerabilities and evidence limitations;
- BO-SEC disagreement preserved through TAS;
- mandatory security gate with SEC manually excluded;
- implicit material security recognized through the cybersecurity domain;
- no double counting of overlapping roles;
- privacy screening before script input;
- missing connector and jsonschema fallback behavior;
- historical 1.0.0 through 1.2.1 import and 1.2.2 strict export;
- current-user language policy and synthetic artifact output.

Simulated or static checks do not substitute for this host gate. Mark NOT RUN if installation or live host execution is unavailable.

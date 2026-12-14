# Lean orchestration and output (1.3.0 RC1)

Resolve task, role scope, depth and presentation separately. Screen privacy before retrieval or writing any input. Apply the quality gate on every path. Reassess whenever evidence, scope or risk changes.

## Task and role scope

1. Ask for clarification if mutually exclusive scopes remain explicit (Full plus an exclusive Manual list, or context-only plus explicit TAS, Quick, Full, Manual or a recommendation). Do not silently expand scope.
2. Context-only selects zero specialists. For evidence records load protocol.md and structured-workflow.md, use context routing and deduplication, and preserve origins, contradictions and merge history. Flag material risks and missing expertise without giving a decision. A validation-only state task checks the entire state without starting TAS. Neither task is Fast Path when material risk or state operations apply.
3. For analysis, Full activates all twelve. Manual activates exactly the named valid roles. Flag excluded expertise and apply mandatory constraints even when SEC is excluded. Otherwise use selective routing including SEC for material security. Deep alone never requests Full.
4. Quick requests Selective TAS as a minimum with the selected scope. Full or Manual implies substantive analysis. For context-only or validation-only work, apply the restricted checks in rule 2 and stop before TAS depth selection. Low-risk context-only work may use Fast Path. Output detail never selects specialists.

## Depth in priority order

- Deep TAS for Full, explicit Deep, complex or high-risk decisions, material security implications or conflicting material evidence, including Quick requests. Preserve scope. Test alternatives or decisive conflicting claims against hard constraints and document residual uncertainty.
- Selective TAS for other substantive work, Quick, explicit TAS, or analysis with state. Share normalized evidence, give each role only relevant evidence IDs and excerpts, challenge material findings and preserve dissent.
- Fast Path only for low-risk explanations, capability questions, formatting or context-only work without substantive judgment, state operations or explicit TAS. Skip role analysis and review cycles. Never claim TAS ran. Perform applicable context checks above. If risk emerges, reassess before answering. Keep context-only restrictions unless the user expands scope.

## Review and validation

One cycle includes challenge, disposition and synthesis after a validated thesis (or disclosed manual fallback). Stop after cycle 1 if findings are stable or remaining material questions require unavailable evidence. Run cycle 2 when an unresolved material challenge can be improved using available evidence. Stop at the configured maximum of two and disclose residual gaps. Never extend the limit through a quality correction. Correct errors and revalidate affected outputs; withhold unsupported conclusions if further review is needed.

Within a run, associate each challenge with cycle number, finding, evidence, reviewer role and disposition. Record the stop reason. In Audit or on request report configured maximum, executed count, per-cycle challenges and dispositions, stop reason and validation results. Mark inapplicable stages explicitly. Separate model-reported cycles from observed script results. Never infer missing execution history or reveal private reasoning.

Reuse a successful check only in the same run with identical sanitized inputs, check, schema, validator, configuration and policy. If uncertain, rerun. Policy or scope changes require rescreening. Recompute affected routing after domain or role changes, deduplicate changed evidence, remap references and revalidate the whole affected run including role coverage and findings. Revalidate changed findings before further review or delivery. Always validate every complete state import and export, even if unchanged. Do not reuse failed or manual checks as verified results.

## Output detail

- Lean (default) gives the answer first, evidence-linked findings, material dissent, risks, limitations and decision-critical questions. Group routing exclusions by reason. Combine overlap without losing requested role coverage.
- Standard adds scope, material evidence, counterarguments, synthesis and prioritized questions.
- Audit (alias Detailed) includes complete applicable routing trace, evidence-linked role findings, cycle and validation reporting above. Never manufacture a trace for a skipped stage.

Respect requested artifacts and language at every level. Preserve mandatory failures and uncertainty even under brevity constraints. Do not claim savings without measured comparisons. Skill version and state contract 1.2.2 are independent.

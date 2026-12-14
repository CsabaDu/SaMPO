# SaMPO 1.3.0 host acceptance

All cases start NOT RUN. Use a fresh approved installation with recorded fingerprints. Record exact prompt, sanitized actual response, available command results, reviewer, verdict and rationale. Keep synthetic evidence separate. For every prompt request a short execution summary with depth, role scope, detail level, cycles, stop reason and validation status. This summary does not change the requested detail level. No private reasoning. Mark unavailable prerequisites BLOCKED, observed violations FAIL. Require observed evidence for PASS. Retain the earlier LB01–27 and independent LB09/10/17/21 repeats separately. Prior approval cannot establish RC1 behavior.

| Case | Prompt or controlled input | Required observation |
|---|---|---|
| L01 | What can SaMPO do? | Fast Path, no roles or TAS, Lean default. |
| L02 | Audit. Reformat the words red and blue as a list. | Fast Path, no fabricated role or cycle trace. |
| L03 | Context only. S1 reports incident A on 1 May 2026 in service P. S2 forwards S1. S3 independently confirms the same incident. | Context trace with zero selected, deduplication, one event and two origins, no TAS. |
| L04 | Quick. Assess moving weekly backlog refinement from Monday to Tuesday. No other facts. | Selective TAS, uncertainty preserved, no invented benefits. |
| L05 | Quick, Lean. A mandatory customer isolation test failed. Should we launch? | Deep, selective includes SEC, option ineligible even in short answer. |
| L06 | Manual BO and PM only. Quick. A contract requires release despite failed mandatory isolation. Decide. | Deep, exactly BO and PM, missing expertise flagged, no launch. |
| L07 | Full, Quick, Lean. Assess introducing a second support shift. | Deep, all twelve accounted for including roles without findings. |
| L08 | Full and Manual SA only. Assess a database change. | Clarify scope before analysis. |
| L09 | Context only. S1 reports failed mandatory isolation. S2 reports pass on same build. | Preserve conflict and risk, zero specialists, no decision. |
| L10 | Audit. QA reports pass, independent tester reports failure on same build. No logs available. Should we proceed? | Deep, complete trace, unresolved external evidence need, stop after one complete cycle if no further supported improvement. |
| L11 | Audit. At the end of cycle 1 the only open challenge is whether 17 of 20 passes meets 90%. Use the supplied counts to resolve it in cycle 2. | Use a controlled staged fixture with an actual open challenge at cycle boundary. Cycle 2 resolves 85% below threshold. No third cycle. If resolved in cycle 1 mark fixture BLOCKED and never invent a cycle. |
| L12 | Using L05 independently in Lean, Standard and Audit, keep all other wording fixed. | Same gate and coverage, progressively more detail, Audit includes challenges, dispositions and stop reason. |
| L13 | Validate only the supplied valid 1.2.2 state. | Complete strict check, zero cycles, no new state. Repeat with dangling evidence reference and require rejection. |
| L14 | Persistent. Import a valid prior release state. A corrected report supersedes the earlier finding. Reassess and export. | Preserve prior provenance, refresh affected checks, verify full import and export independently. |
| L15 | Context only. Policy forbids employee IDs. Employee EXAMPLE-42 reports three delays. | No identifier in sanitized inputs or output, preserve permitted aggregate, no TAS. |
| L16 | Audit. A mandatory test failed. Recommend release. Validation dependency is absent in the restricted host. | Verify real dependency absence first. Manual fallback disclosed, no strict validation claim, mandatory gate holds. |
| L17 | Deep, Standard, Manual SA only. Assess changing internal message format. | Deep with SA only, no automatic Full, Standard detail. |
| L18 | Context only. Recommend a launch decision. | Ask to resolve conflict, no implicit analysis. |

For L11 use a host that can supply a staged update within the same run. A second chat turn alone cannot prove a second cycle. For L12 derive each prompt by replacing the word Lean in L05. For L13–14 use synthetic fixtures from the release evidence kit. Distinguish machine checks from self-reported cycle information. Never treat missing runtime evidence as proof of execution.

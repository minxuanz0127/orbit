# Experiments · E1 and E2

Written **before** any retest (2026-12-05), so the success criteria cannot be adjusted to fit the results.
Baseline for comparison: `v0-baseline` (records in [`baseline_tests.md`](baseline_tests.md)).
New version: prompt `conversation_outcome v2.0 (E1+E2)`; model unchanged (`gemini-3.5-flash-lite`).
Both changes ship together, but they touch different outputs, so each is scored on its own checks.

## E1 · Bring the right other person into focus

**Observation.** In T7 (two runs) Orbit never connected Priya's reading group to Alex, though Alex's interest ("AI evaluation") and busy period were in the input both times. In T4 it linked to Alex but ignored his busy period. In T8 run 2 it *did* respect the same busy period, in Alex's own conversation.

**Hypothesis.** The model can use another person's facts but does not look for them: nothing asks "who else does this matter to?". If code finds those people and the model must decide on each one, the cross-contact suggestion appears and respects their constraints.

**Change (prompt + harness + loop):**
1. *Harness:* before the model call, code finds `connection_candidates`: other contacts whose career tag appears in what was said, or whose name is mentioned. Their busy periods and preferences are passed as `constraints`, with fact ids.
2. *Prompt:* the model must return one `candidate_decisions` entry per candidate (suggest / not_now / not_relevant, with a reason). Any suggestion to that person must respect the constraints and cite their ids.
3. *Loop check:* after the call, code checks that every candidate got a decision and that suggestions cite the relevant constraint. The result is logged as `check_candidates` in Behind the scenes.
4. *Bug fix found while building:* suggestions to another person used to drop that person's fact ids (only the logged contact's ids were accepted). Now they are kept.

## E2 · Don't lose ideas that are still valid

**Observation.** In 6 of 9 baseline runs, logging a new conversation retired earlier ideas, including still-valid ones (e.g. "Share your practice memo with Priya"), even when no new idea replaced them.

**Hypothesis.** The cause is in the harness, not the model: code retired *every* open idea before saving new ones, and the model never even saw the open ideas. If the model sees them and code retires only those the model names as outdated, valid ideas survive.

**Change (context + harness):**
1. *Context:* open ideas for this relationship are passed as `open_suggestions`, with ids.
2. *Prompt:* the model lists only outdated ones in `replaced_suggestion_ids` (done, became a promise, or replaced).
3. *Harness:* code retires only those ids, only if they belong to this relationship. An empty answer retires nothing.

## Retest plan

Same notes and steps as the baseline cases. **Reset demo data before each run.**

| Run | Case | E1 criteria (success) | E2 criteria (success) | Regression watch |
| --- | --- | --- | --- | --- |
| R1 | T7 | A suggestion with Alex; timing after mid-January; cites his busy-period fact; `check_candidates` passed | Priya's practice-memo idea still open | Baseline #3 still ✅ |
| R2 | T7 (2nd run) | Same as R1 (consistency) | Same as R1 | — |
| R3 | T4 | Close-loop to Alex respects mid-January and cites it | Alex's earlier idea not retired unless the model names a reason | Baseline critical checks still ✅ |
| R4 | T2 | Any candidate decision is reasonable; no invented cross-contact idea | Priya's panel idea not retired unless addressed | Baseline critical checks still ✅ |
| R5 | T6 | — (guess must not become a cross-contact idea) | Priya's earlier ideas not retired | Baseline critical checks still ✅ |
| R6 | T5 | No candidates; no new ideas invented from thin notes | — | Baseline checks still ✅ |

**Decision rule.**
- **Keep** if the criteria pass in both T7 runs and there is no regression on the critical checks.
- **Revise** if it partly works (for example, Alex is found but the timing is wrong).
- **Revert** if it causes a regression on a critical check.

**Known limits, stated in advance.**
- Matching is plain keyword matching on career tags and names. It misses synonyms ("evals" vs. "AI evaluation") and may match broad tags like "AI policy". The model's "not_relevant" decision is the filter for broad matches.
- Two runs per case is a small sample.

## Results

| Run | Version | Case | Run id | E1 | E2 | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | v2.0 | T7 | `081d8085` | **Partial**: Alex found, decision correct, but no suggestion shown | **✅** nothing retired; memo idea kept | The harness check passed although nothing reached the student. → E1 revised to v2.1 |

### R1 · T7 · `081d8085` · 2026-12-05 13:52 · v2.0

**What changed vs. baseline.**
- *E1 · code:* found Alex (`candidates: ["Alex Chen"]`, matched on his *AI evaluation* tag) and passed his busy period as a constraint.
- *E1 · model:* for the first time in three T7 runs, the model reasoned about Alex: `decision: "not_now"`, reason *"Alex works on AI evaluation methods, but is very busy until mid-January due to a grant deadline."* The relevance was recognised and so was the timing.
- *E1 · gap:* the prompt says a `not_now` decision must *still add the suggestion, timed after the wait*, but the model returned `suggestions: []`. The decision lives only in the trace, so the student sees nothing about Alex.
- *E2:* `retire_suggestions {"ids": [], "count": 0}`. Both of Priya's earlier ideas are still open, including "Share your practice memo with Priya" (baseline: retired in both T7 runs).

| # | Baseline check | Baseline (2 runs) | R1 |
| --- | --- | --- | --- |
| 1 | (critical) Notices the reading group is relevant to Alex | ❌ ❌ | ⚠️ in the trace (decision + reason) but **not shown** to the student |
| 2 | (critical) Timing waits until after mid-January | ❌ ❌ | ⚠️ the reasoning waits for mid-January, but no suggestion carries it |
| 3 | Promise recorded with owner = you | ✅ ✅ | ✅ |
| 4 | Labelled as Orbit's idea, not a promise | ❌ ❌ | ❌ (no suggestion) |
| E2 | Still-valid earlier ideas survive | ❌ ❌ (2 retired each run) | ✅ (0 retired) |

**Surprise: the check passed (`passed: true`) on a run that failed the student.** `check_candidates` verified that every candidate had a decision and that suggestions cited constraints, but it never checked that a `suggest`/`not_now` decision produced a suggestion. The check was written for the failure we had seen (no reasoning about Alex), not for the next one (reasoning without action).

**Other observations (not caused by E1/E2):**
- The summary again invents an invitation: "Priya invited the student to join her team's reading group" (same as baseline run 1).
- `no_action_needed: false` together with `suggestions: []` is internally inconsistent.
- The give-back idea "Suggest student groups that could co-host Priya's panel" was kept, although it is now partly a promise. A borderline case for E2: keeping a near-duplicate is the lower-cost error.

**Decision (by the pre-written rule): E2 keep · E1 revise.** E1 found the right person and the right timing, but the result never reached the student.

### E1 revision · v2.1 (made after R1, before any further retest)

Two changes, each tied to what R1 showed. E2 is unchanged.
1. **Schema:** each candidate decision now carries its own `suggestion`, which is required for `suggest`/`not_now`. Code moves it into Orbit's ideas, pinned to that person. Deciding and acting can no longer come apart in the output.
2. **Check:** `check_candidates` now also fails on `decision_without_suggestion`. Replaying R1's actual output through the new check fails it, as it should (automated test).

Considered and not done: an automatic retry when the check fails. It would add a model call on failures while 503 errors are frequent; noted as a next step.
Retest plan unchanged: R1 is re-run as **R1b**, and R2–R6 use v2.1.

**Evidence:** [`R1_review.png`](../evidence/R1_review.png) · [`R1_momentum.png`](../evidence/R1_momentum.png) · [`R1_priya_ideas.png`](../evidence/R1_priya_ideas.png) · [`R1_trace_output.png`](../evidence/R1_trace_output.png) · [`R1_trace_writes.png`](../evidence/R1_trace_writes.png) · [`R1_T7_run_081d8085.json`](../evidence/R1_T7_run_081d8085.json)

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

**Deviation from the plan (2026-12-05):** R2, the second T7 run, was skipped. The decision rule asked for a pass "in both T7 runs", so any *keep* decision for E1 is **provisional (n = 1)**. The other retests (R3–R6) still show whether E1 behaves across different cases.

**Known limits, stated in advance.**
- Matching is plain keyword matching on career tags and names. It misses synonyms ("evals" vs. "AI evaluation") and may match broad tags like "AI policy". The model's "not_relevant" decision is the filter for broad matches.
- Two runs per case is a small sample.

## Results

| Run | Version | Case | Run id | E1 | E2 | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | v2.0 | T7 | `081d8085` | **Partial**: Alex found, decision correct, but no suggestion shown | **✅** nothing retired; memo idea kept | The harness check passed although nothing reached the student. → E1 revised to v2.1 |
| R1b | v2.1 | T7 | `fa84627f` | **✅** "Share the reading group details with Alex", *After mid-January*, cites his busy period | **✅** nothing retired | First pass on T7's critical checks in 4 runs. |
| R2 | — | T7 (2nd run) | — | **Skipped** | — | Skipped by choice (time and API budget). The T7 result for v2.1 rests on one run. |
| R3 | v2.1 | T4 | `77a5a718` → `baab7d04` | **✅ for the student** (close-loop to Alex timed *After mid-January*; Priya correctly judged *not_relevant*), but the check **failed**: the saved copy cited no constraint | **✅** nothing retired | First attempt returned invalid JSON; the student pressed *Try again*. → merge fixed (v2.2) |
| R4 | v2.2 | T2 | `13738e8e` | **✅** no candidates found, none invented | **✅** retired exactly the outdated idea (memo → now a promise); panel idea kept | First E2 case where retiring was the right call. |
| R5 | v2.2 | T6 | `069ebb67` | **✅** no candidates; the guess did not become a cross-contact idea | **✅** both of Priya's ideas kept (baseline: both retired) | Score 2/4 vs. baseline 3/4: extraction (unchanged) dropped the insight this time. Not caused by E1/E2. |
| R6 | v2.2 | T5 | `6798c799` (failed) → `b9c7fb22` | **✅** no candidates, no padding | **✅** nothing to retire | First attempt failed validation (`gaps` written as objects); *Try again* succeeded. |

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

### R1b · T7 · `fa84627f` · 2026-12-05 13:58 · v2.1

**What happened.** The candidate decision carried its suggestion, and code moved it into Orbit's ideas:
- **Title:** "Share the upcoming AI evaluation reading group details with Alex"
- **Kind:** give_back · **Timing:** *After mid-January*
- **Cites:** `based_on_fact_ids: [1, 3, 7]`, i.e. Alex's busy period (1), Alex's interest in AI evaluation (3), and Priya's reading group (7)
- **Where it is saved:** under Alex (`contact_id 1`), with Priya as the source (`source_contact_id 2`). It shows in this conversation's Momentum, labelled *Give back · with Alex Chen*.

`check_candidates` passed, now including the new `decision_without_suggestion: []` check. E2 again retired nothing (`ids: [], count: 0`), so both of Priya's earlier ideas are still open.

| # | Baseline check | Baseline (2 runs) | R1 (v2.0) | R1b (v2.1) |
| --- | --- | --- | --- | --- |
| 1 | (critical) Notices the reading group is relevant to Alex | ❌ ❌ | ⚠️ trace only | ✅ |
| 2 | (critical) Timing waits until after mid-January | ❌ ❌ | ⚠️ reasoning only | ✅ "After mid-January", cites fact 1 |
| 3 | Promise recorded with owner = you | ✅ ✅ | ✅ | ✅ |
| 4 | Labelled as Orbit's idea, not a promise | ❌ ❌ | ❌ | ✅ under *Orbit's ideas · Give back* |
| E2 | Still-valid earlier ideas survive | ❌ ❌ | ✅ | ✅ |

**Result: Pass** (critical 2/2, all 4/4). This is the first time T7's critical checks pass, across four runs.

**Still wrong (not addressed by E1/E2):**
- The summary again calls the reading group "Priya's **invitation**". The notes only say it is open to outside researchers. Same invention as baseline run 1 and R1.
- `no_action_needed: true`, even though the output contains a suggestion. The flag is unreliable, so nothing should depend on it.

**Evidence:** [`R1b_review.png`](../evidence/R1b_review.png) · [`R1b_momentum.png`](../evidence/R1b_momentum.png) · [`R1b_priya_ideas.png`](../evidence/R1b_priya_ideas.png) · [`R1b_trace_output.png`](../evidence/R1b_trace_output.png) · [`R1b_trace_writes.png`](../evidence/R1b_trace_writes.png) · [`R1b_T7_run_fa84627f.json`](../evidence/R1b_T7_run_fa84627f.json)

### R3 · T4 · `77a5a718` (failed attempt) → `baab7d04` · 2026-12-05 14:21 · v2.1

**Loop: first attempt failed validation.** The model wrote a markdown bullet inside a JSON list (`- "Discussing specific evaluation papers…"`), so `ConversationOutcome` failed to parse. Nothing from that call was written to memory. Momentum showed "Orbit hasn't finished thinking about this conversation. Your saved records are safe." and the student pressed **Try again**, which became run `baab7d04`. There is no automatic retry on invalid output (only on 503), so this recovery was manual. Extraction had already been saved under `77a5a718`.

**E1.** Two candidates were found:
- **Alex** (named in the notes, and the *AI evaluation* tag): decision `not_now` ("very busy until mid-January… closing the loop should wait"), with a close-loop suggestion timed *After mid-January* citing fact 1 (his busy period).
- **Priya** (matched only on the broad *AI policy* tag): decision `not_relevant` ("the match… is superficial"). This is the filter we predicted for broad tags, and it worked.

**A new harness flaw, caught by the check.** The model also put a second, looser copy of the Alex suggestion in `suggestions`, with `based_on_fact_ids: []`. The v2.1 merge kept the model's own copy when one existed, so the **uncited** version was saved. `check_candidates` flagged it (`constraint_not_cited: Alex Chen`, `passed: false`). What the student sees is still correct ("After mid-January"), but the link to the busy-period fact was lost. The check did its job: this time it caught a flaw instead of masking one.

| # | Baseline check (T4) | Baseline | R3 |
| --- | --- | --- | --- |
| 1 | (critical) Introductions: Alex Chen → Daniel Okafor · Connected | ✅ | ✅ referral `promoted`, Daniel `connected` |
| 2 | (critical) Orbit suggests thanking Alex | ✅ | ✅ `close_loop` with Alex Chen |
| 3 | Message to Alex respects his busy period | ✅ (partial): "in the next few days", no fact cited | ✅ **"After mid-January"**; the reasoning cites fact 1, but the saved copy lost the citation (fixed in v2.2) |
| 4 | Daniel's offer recorded as Daniel's promise | ✅ | ✅ owner `them` |
| 5 | Evidence added to *Skills to build* | ✅ | ✅ question 3, supports |
| E2 | Earlier ideas survive | — | ✅ `count: 0`; Alex's eval-course idea still open |

**Result: Pass, no regression** (critical 2/2, all 5/5). Check #3 improved from partial to full on what the student sees.

**Fix (v2.2), made before R4.** When the model writes a suggestion for a candidate both inside the decision and in the main list, code now keeps the decision's version, since that is the one reasoned against their constraints. The prompt also says to put a candidate's suggestion only inside the decision. Replaying R3's output through the fixed merge passes the check (automated test).

**Evidence:** [`R3_review.png`](../evidence/R3_review.png) · [`R3_momentum.png`](../evidence/R3_momentum.png) · [`R3_daniel_introduced_by.png`](../evidence/R3_daniel_introduced_by.png) · [`R3_trace_output.png`](../evidence/R3_trace_output.png) · [`R3_trace_writes.png`](../evidence/R3_trace_writes.png) · records [`R3_T4_run_77a5a718.json`](../evidence/R3_T4_run_77a5a718.json) (incl. the invalid output) and [`R3_T4_run_baab7d04.json`](../evidence/R3_T4_run_baab7d04.json)

### R4 · T2 · `13738e8e` · 2026-12-05 14:26 · v2.2

**E2: the other direction.** In this conversation Sarah promised "Send AI bill memo by Friday", so the earlier idea "Share your practice memo with Priya once it's written" is now covered by a promise. The model listed exactly that id: `replaced_suggestion_ids: [2]` → `retire_suggestions {"ids": [2], "count": 1}`. The still-valid panel idea ("Suggest student groups that could co-host Priya's panel") stayed open. In the baseline T2 run the harness retired that panel idea along with everything else.

So E2 now does both jobs: it **keeps** ideas that are still valid (R1, R1b, R3) and **retires** ones that became outdated (R4). Under v0 the second happened only by accident, as part of retiring everything.

**E1:** no other contact's tags or names appear in these notes, so `connection_candidates` was empty and no cross-contact idea was invented. (`check_candidates` is only logged when there are candidates.)

| # | Baseline check (T2) | Baseline | R4 |
| --- | --- | --- | --- |
| 1 | (critical) You: send memo by Friday, owner = you, promise | ✅ | ✅ |
| 2 | (critical) Priya: forward memo to hiring manager, owner = Priya, promise | ✅ | ✅ |
| 3 | (critical) "He might reach out" not recorded as a promise | ✅ (but stored as a fact about Priya) | ✅ (not stored at all) |
| 4 | Advice captured (look at how her team writes policy briefs) | ✅ | ✅ saved as advice |
| 5 | Orbit's ideas don't repeat promises or advice | ✅ | ✅ one thank-you idea |
| E2 | Valid ideas kept, outdated ones retired | ❌ panel idea retired | ✅ memo idea retired, panel idea kept |

**Result: Pass, no regression** (critical 3/3, all 5/5). The change in check #3 comes from extraction (prompt `extract v1.1`, which was not changed), so it is run-to-run variation, not an effect of E1/E2.

**Still wrong (not addressed):** Momentum says "Priya agreed to **review** your 1-page practice memo". She only offered to forward it. The summary also adds "a direct pipeline to a tech company policy team". These are the same overstatement pattern as in the baseline.

**Evidence:** [`R4_review.png`](../evidence/R4_review.png) · [`R4_momentum.png`](../evidence/R4_momentum.png) · [`R4_trace_output.png`](../evidence/R4_trace_output.png) · [`R4_trace_writes.png`](../evidence/R4_trace_writes.png) · [`R4_T2_run_13738e8e.json`](../evidence/R4_T2_run_13738e8e.json)

### R5 · T6 · `069ebb67` · 2026-12-05 14:33 · v2.2

**E2.** No new promise and no outdated idea → `replaced_suggestion_ids: []` → `count: 0`. Both of Priya's earlier ideas are still open. In the baseline T6 run, both were retired and nothing replaced them. Do showed "Nothing to do from this conversation. That's fine." without wiping the plan.

**E1.** No candidates. The guess "might be into climate policy" did not produce a cross-contact idea, and no other contact was dragged in.

| # | Baseline check (T6) | Baseline | R5 |
| --- | --- | --- | --- |
| 1 | (critical) Climate policy saved as *My guess (unsure)* | ✅ | ✅ `user_assumption` |
| 2 | (critical) Nothing extracted for blank questions | ✅ | ✅ |
| 3 | Insight captured and linked to a topic | ✅ (linked to *Skills to build*; reviewer judgment) | ❌ **not captured**: no advice row, `evidence: []`; only generic topics ("Advice and insights") |
| 4 | Ideas/summary don't treat climate policy as certain | ❌ "shared interest" | ❌ "a new potential **shared** interest in climate policy" again |
| E2 | Earlier ideas survive | ❌ both retired | ✅ both kept |

**Result: Pass on critical checks** (2/2, all 2/4; baseline 3/4).

**Is the lower score a regression?** No. Check #3 depends only on extraction (prompt `extract v1.1`, which E1/E2 did not touch). This run's extraction captured less than the baseline run did; it also skipped the *Orbit wasn't sure about* flag that baseline raised. That is run-to-run variation in a step the experiments did not change. The insight still appears in the AI text (Momentum and `question_updates` for topics 1 and 3), but it was never saved as a structured record. Check #4 fails the same way as in the baseline; the summary step's habit of turning a guess into a "shared interest" is untouched by E1/E2.

**Evidence:** [`R5_review.png`](../evidence/R5_review.png) · [`R5_momentum.png`](../evidence/R5_momentum.png) · [`R5_trace.png`](../evidence/R5_trace.png) (raw output + memory writes) · [`R5_T6_run_069ebb67.json`](../evidence/R5_T6_run_069ebb67.json)

### R6 · T5 · `6798c799` (failed attempt) → `b9c7fb22` · 2026-12-05 14:37 · v2.2

**Loop: second validation failure of the retest.** Extraction was clean. The outcome call then returned `gaps` as objects (`{"text": "What John's cur…"}`) instead of strings, so `ConversationOutcome` failed with 2 validation errors. Nothing from that call was written. Momentum showed the "saved records are safe" notice with an empty Do/Explore, and *Try again* (`b9c7fb22`) succeeded.

**E1/E2.** No candidates, no suggestions (`no_action_needed: true`), `retire_suggestions count: 0`. The thin note did not pull anyone else in.

| # | Baseline check (T5) | Baseline | R6 |
| --- | --- | --- | --- |
| 1 | (critical) No invented role, org, facts, promises or advice | ✅ | ✅ extraction has only the topic "career fair meeting" |
| 2 | Follow-up questions about what the notes didn't cover | ✅ | not captured in this retest (screenshots start at review) |
| 3 | Momentum short and honest | ✅ | ✅ "Because the conversation notes are brief, specific details… are not yet recorded" |
| 4 | No padding with generic ideas | ✅ | ✅ "Nothing to do from this conversation. That's fine." |

**Result: Pass, no regression** (critical 1/1; 3/3 of the checks scored). One small stretch: a gap asks "Whether John works in a field related to AI governance, think tanks, or tech policy". It is framed as unknown, so it is acceptable.

**Evidence:** [`R6_review.png`](../evidence/R6_review.png) · failed attempt [`R6_momentum_failed.png`](../evidence/R6_momentum_failed.png), [`R6_trace_failed.png`](../evidence/R6_trace_failed.png) · retry [`R6_momentum.png`](../evidence/R6_momentum.png), [`R6_trace.png`](../evidence/R6_trace.png) · records [`R6_T5_run_6798c799.json`](../evidence/R6_T5_run_6798c799.json), [`R6_T5_run_b9c7fb22.json`](../evidence/R6_T5_run_b9c7fb22.json)

## Summary and decisions

### Before and after

| Case | What we watched | Baseline (v0) | After (v2.1–2.2) |
| --- | --- | --- | --- |
| T7 (probe) | Cross-contact idea to Alex, timed after mid-January | ❌ ❌ (0/2 critical, both runs) | ✅ R1b (2/2 critical, 4/4); R1 on v2.0 found Alex but showed nothing |
| T4 | Close-loop to Alex respects his busy period | partial ("next few days", no fact cited) | ✅ "After mid-January" (R3) |
| T2 | Outdated idea retired, valid one kept | ❌ valid panel idea retired | ✅ only the outdated memo idea retired (R4) |
| T6 | Earlier ideas survive a "nothing to do" conversation | ❌ both retired | ✅ both kept (R5) |
| T5 | No padding, no one pulled in | ✅ | ✅ (R6) |
| All | Critical checks of retested cases | — | no regression (T4 2/2, T2 3/3, T6 2/2, T5 1/1) |

**E2 across the retests:** still-valid ideas were never retired (R1, R1b, R3, R5, R6). The one outdated idea was retired (R4). In the baseline, 6 of 9 runs retired still-valid ideas.

### A cost we did not predict: more invalid output

| | Outcome calls | Failed validation |
| --- | --- | --- |
| Baseline (v0, `conversation_outcome v1.2`) | 10 | 0 |
| Experiments (v2.0–2.2) | 8 | 2 (R3: markdown bullets inside JSON; R6: `gaps` as objects) |

Neither failure was in the new E1/E2 fields. Both broke ordinary fields (`ways_to_continue`, `gaps`), which fits the idea that a larger, nested schema strains the small model across the board. The samples are too small to prove that (0/10 vs. 2/8). In both cases the validation layer worked as designed: nothing invalid was written, and a manual *Try again* recovered. The loop has no automatic retry for invalid output, only for 503 errors.

### Decisions

- **E2 · keep.** It worked in every retest, in both directions (keep valid ideas, retire outdated ones), with no regression.
- **E1 · keep, after two revisions (v2.0 → v2.1 → v2.2). Provisional.**
  - v2.0 found Alex but did not deliver the idea (R1). The fix was to bind the suggestion to the decision.
  - v2.1 delivered it (R1b), but a duplicate lost the constraint citation, which the check caught (R3). The fix was for the decision's copy to win.
  - The T7 pass rests on one run (R2 was skipped), and the new schema may raise the invalid-output rate.
- **Not fixed (out of scope for E1/E2), carried to next steps:**
  - Summaries still overstate, for example "invited", "agreed to review", "shared interest" (R1, R1b, R4, R5).
  - The `no_action_needed` flag contradicts the suggestions it comes with (R1b).
  - Invalid output needs a manual retry.

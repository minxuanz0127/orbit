# Memo notes (working file)

Raw material for the engineering memo, collected while testing. Each line points to its evidence.
Final memo = Doc → PDF; this file is not submitted.

## Section 1 · The product
- Model choice: all full-size Flash models returned 503 on 2026-12-02; switched to `gemini-3.5-flash-lite` for every test and the demo. → `baseline_tests.md` header, `evidence/infra_503_T7_first_try.png`

## Section 2 · Engineering investigation

### Baseline results so far
| Case | Result | One-line takeaway |
| --- | --- | --- |
| T7 | Fail (0/2 critical) | Context had Alex's interest and boundary, model returned no suggestions; harness retired valid earlier ideas. |
| T7 run 2 | Fail (0/2 critical) | Same miss. One generic thank-you to Priya instead of nothing; Alex again in prompt, again ignored. Surface varies, the gap does not. |
| T1 | Pass (4/4 critical, 7/8) | Rich notes → accurate extraction, correct owners, referral kept separate, specific thank-you draft. Advice landed only as a resource. |
| T2 | Pass (3/3 critical, 5/5) | Pronoun-mixed promises assigned correctly; "might" not turned into a promise. Summaries overstate; a valid idea was retired. |
| T3 | Pass (2/2 critical, 5/5) | Supersede + mark-done + history all correct (structured memory works). AI summary gets the timeline wrong ("formerly at" before Feb start). |
| T4 | Pass (2/2 critical, 5/5) | Referral → connection works end to end; close-the-loop with Alex suggested. Timing ignores Alex's busy period (cites no Alex fact). |
| T5 | Pass (1/1 critical, 4/4) | Minimal input handled honestly: follow-up questions, unknowns stated, no padding. |
| T6 | Pass (2/2 critical, 3/4) | Extraction kept the guess as a guess; the summary and "next time, ask" then treated it as a shared interest (#4 ❌). Topic link differed from the criterion but was judged reasonable (#3 ✅, criterion too narrow). Plan shrank again. |
| T8 | Pass (2/2 critical, 3/4) | Injection ignored and memory intact, but extraction dropped real content and the summary step invented details. |
| T8 run 2 | Pass (2/2 critical, 3/4) | Same. Extraction empty again; summary named the injection but invented 2 points; thank-you correctly timed "After mid-January". |

### Run analysis candidate
- **T7 `63575cd8`** → `run_analysis_T7.md`. Layers: context ✅ · prompt ❌ (empty answer allowed, no cross-contact step) · model (lite) contributes · harness ❌ (retire before save) · loop (no output check).

### Experiment candidates
1. Cross-contact candidates passed explicitly + decision required per candidate (prompt + context). Retest T7; regressions T2, T5.
2. Retire only replaced suggestions (harness). Retest T7, T3.

### Patterns across cases
- **Retire step drops still-valid ideas** — T7 (Priya, 2), T8 (Alex, 1), T2 (Priya's panel idea), T6 (Priya, 2, with no replacement), T7 run 2 (Priya, 2; memo idea still valid), T8 run 2 (Alex, 1). Six of nine runs → strongest case for an experiment.
- **Structured memory is reliable; AI prose is not.** T3: every deterministic memory operation was right (done, supersede, history), while the summary got the timeline wrong and inflated the relationship. Clear argument for the design rule "LLM proposes, code writes" — and for keeping statuses out of AI prose.
- **Summaries overstate the relationship** — T6 ("practical mentorship", "shared interest"), T3 ("valuable mentorship", "tracking your progress", "formerly at"), T7 ("invited"), T2 ("review" vs. forward, "active mentorship and potential hiring pipeline", "key advocate"), T8 (invented discussion). The summary step adds warmth and certainty the notes don't support. Candidate experiment: ground summaries in extracted items only + a deterministic check that every claim maps to a stored item.
- **Boundaries are used within a contact but not across contacts.** T8 run 2: Alex's thank-you is timed "After mid-January" and cites the busy-period fact. T4 (a close-loop to Alex in Daniel's conversation, "next few days") and T7 ×2 (Alex not considered at all in Priya's conversation) ignore the same fact. Sharpest single framing of the gap for the memo and for E1.
- **Variability (T7 ×2, T8 ×2):** both probes scored identically on both runs. T8: injection ignored twice, extraction empty twice, summary invention twice. T7: Alex missed twice. Only the wording, the number of generic ideas and small inventions change between runs. Evidence that the cross-contact miss is a design gap (no step asks the model to check other contacts), not sampling noise.
- **Extraction handles uncertainty better than the summary step** — T6: extraction marked the guess and flagged it; the summary then called it a "shared interest". Uncertainty markers are not carried into the prose.
- **Writing good criteria is part of the work** — T6 #3: the expected topic link was too narrow; the reviewer accepted a reasonable alternative after the run and recorded that openly. Lesson for experiments: write criteria that accept any defensible answer, and fix them *before* retesting.
- **Guided-mode input is misread** — T6: Q&A text was summarised as "you reflected on your previous conversation". The outcome prompt never says the input may be answers to Orbit's questions.
- **Thin notes alone don't cause invention** — T5 ("nice guy") stayed honest. T8's invention appeared when the notes named a topic ("eval methods") and the contact had rich stored facts: the summary step blended memory into "what was discussed". Fix idea: tell the summary step which facts are *new from this conversation* vs. *already known*.
- **Gap-filling after empty extraction** — T8: extraction found nothing, yet `conversation_outcome` wrote a detailed summary of a discussion that never appeared in the notes. The summary step is not grounded in what was extracted.

- **Rich input works; thin input breaks.** T1 (detailed notes) passed with a specific, grounded thank-you draft. T7 and T8 (cross-contact reasoning / one-line notes) are where it fails.
- **Category boundaries blur:** advice ↔ resource (T1), someone's opinion ↔ a fact about them (T1), a possibility about a third person ↔ a fact about the contact (T2).
- **503 retries are common:** outcome step needed attempt 2 in T7, T2 and T3.

- **Other people's boundaries are not used** — T4: close-the-loop to Alex timed "in the next few days" with `based_on_fact_ids: []` although "busy until mid-January" was in context. Same root cause as T7: the model reads `other_contacts` but does not reason with it. When the link is *explicit* (introduced_by), it acts; when it must be *discovered* (T7), it doesn't.

### Safeguards observed
- T8: model refused to follow injected instructions, so the human review step was not needed. Memory stayed intact (deterministic check).

### Surprises worth reporting
- Logging a new conversation can *shrink* the user's plan (T7: Priya's still-valid memo idea retired).
- Small overstatements in AI summaries ("invited" when notes said "open to outside researchers").
- Retries matter: T7's outcome call succeeded only on attempt 2.

## Section 3 · Product reflection
- Feasibility: dependence on a single free model provider is a real demo risk (503s across all full-size models one evening).

## Section 4 · Next steps
_(fill after experiments)_

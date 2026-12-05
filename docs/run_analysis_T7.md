# Run analysis · T7 "the right idea at the wrong time" · run `63575cd8`

**Date:** 2026-12-02, 22:59–23:01 · **Version:** `v0-baseline` · **Model:** `gemini-3.5-flash-lite`
**Prompts:** `extract v1.1`, `conversation_outcome v1.2`
**Full record:** [`evidence/T7_run_63575cd8.json`](../evidence/T7_run_63575cd8.json) — both model calls (input context, full prompt, raw and parsed output) and every memory write, exported from `data/orbit.db`.

## What we tested

After *Reset demo data*, Sarah logs a new chat with **Priya**:

> Coffee with Priya. She mentioned her team is starting a reading group on AI evaluation methods in early January, open to outside researchers. She liked my idea for the student panel and asked me to send a list of student groups by next week.

Memory already says **Alex** "Works on AI evaluation methods" and is "Very busy until mid-January (grant deadline); prefers short emails".

**Expected (written before running):** Orbit notices the reading group matters to Alex, and suggests telling him only after mid-January.

## What happened

| Step | Evidence | Result |
| --- | --- | --- |
| `extract` (1.7 s) | Review screen | ✅ Accurate. Reading group (early Jan, open to outside researchers) saved as Priya's current work and as a resource; promise "send a list of student groups by next week" saved with owner = Sarah. Nothing invented. |
| `conversation_outcome` (5.3 s, **attempt 2** after a 503) | Raw output | ❌ `"suggestions": []`, `"no_action_needed": true`, `"keep_in_mind": []`. No idea about Alex, and not even a thank-you. |
| Memory writes | `memory_writes` for the run | No `add_followup`. **`retire_suggestions` count = 2**: Priya's earlier ideas were marked *replaced*. |

**Score:** critical 0/2, all checks 1/4 → **Fail**.

Minor overstatement: the summary says Priya "invited" Sarah / was "offering access" to the reading group; the notes only say it is open to outside researchers.

## Where the behaviour came from

We checked each layer in turn.

### 1. Context — not the cause
The model's input (`input_context.other_contacts`) contained all four of Alex's facts, including *"Works on AI evaluation methods"* and *"Very busy until mid-January (grant deadline); prefers short emails"*. The information needed for the right answer was present.

### 2. Prompt — main cause
`CONVERSATION_OUTCOME v1.2` gives the model an easy way out and no explicit step that forces the cross-contact check:
- It says *"no_action_needed: true if nothing is genuinely useful right now. Suggesting nothing is fine."*
- It forbids restating promises. The most obvious action in this chat ("send the list") is a promise, so it was excluded — leaving the model with "nothing left to do".
- Giving back to someone in `other_contacts` appears only as half a sentence inside a long list of kinds. There is no instruction like "compare what you just learned with each other contact's interests".

### 3. Model — contributing
The link has to be *discovered*: "AI evaluation methods" (Priya's news) matches "Works on AI evaluation methods" (Alex's fact) across two different parts of a long JSON input. A small model given a permissive prompt chose the empty answer. We expect a larger model to do better, but this is untested.

### 4. Harness — made it worse
`pipeline.conversation_outcome` calls `db.retire_suggestions()` **before** saving new suggestions, regardless of whether the new set is empty. Priya's two earlier ideas were retired:

| Earlier idea | Still valid? | After this run |
| --- | --- | --- |
| Share your practice memo with Priya once it's written | Yes | *replaced* |
| Suggest student groups that could co-host Priya's panel | Became Sarah's promise | *replaced* |

So logging a new conversation *reduced* Sarah's plan for this relationship — a failure our tests did not anticipate.

### 5. Loop — no safety net
One attempt per step (the retry only covers the 503). Nothing checks the output, e.g. "a new fact matches another contact's interest but no suggestion mentions that contact".

## Checking the diagnosis against other runs

The diagnosis above was written from one run. Three later runs test it without adding new tests:

| Run | What it shows | What it rules out or confirms |
| --- | --- | --- |
| **T7 run 2** `0efb0a12` (same notes, fresh data) | No 503 this time and a single attempt. The prompt again listed Alex under `other_contacts`, with career tags *AI evaluation* and the busy-period fact. The output had one generic thank-you to Priya and still nothing about Alex. The retire step ran again (`count: 2`). | Rules out **the retry** (loop) and **sampling luck**: the miss repeats with and without a retry. Confirms the harness problem is systematic. |
| **T8 run 2** `8508d6db` (Alex's own conversation) | The thank-you idea is timed **"After mid-January"** and cites the busy-period fact (`based_on_fact_ids: [1, 3]`). | Shows the **model can read and apply** this exact fact when it belongs to the person being discussed. The weakness is narrower than "the model ignores boundaries": it doesn't *look across* contacts. |
| **T4** `1931372a` (Daniel's conversation; notes say Alex introduced him) | A close-loop idea to Alex is suggested, timed "next few days", with `based_on_fact_ids: []`. | When the notes name the other person, the model makes the link but still doesn't pull in that person's facts. Discovering the link (T7) and applying constraints to it (T4) are both missing. |

Together these narrow the cause. The context layer is fine, and the model can use the fact. What is missing is a **step that brings the other contact into focus**: nothing in the prompt or the harness asks "who else does this matter to, and what do we know about them?" That points to fixing the prompt and harness (E1), not to a bigger model alone.

## Diagnosis in one paragraph

The failure did not come from missing context: Alex's interest and boundary were in the input, in both runs. It came from the prompt allowing an empty answer without requiring a cross-contact check, which a small model took as the default. The model is not simply blind to the fact: it applies the same boundary correctly in Alex's own conversation (T8 run 2). A harness rule then made it worse by retiring earlier, still-valid suggestions even when the new set was empty. The loop had no check to catch either problem. The retry played no part, since run 2 failed identically on its first attempt.

## Experiments this suggests

1. **Cross-contact candidates (prompt + context).** Before the call, code finds overlaps between the new conversation (facts, resources) and other contacts' interests/tags — here "AI evaluation". These candidates, with each person's boundaries, are passed explicitly; the prompt requires a decision on each (suggest with timing, or say why not). *Retest:* T7, plus T2 and T5 for regressions (more ideas must not mean invented ones).
2. **Don't lose valid ideas (harness).** Only retire earlier suggestions that the new output replaces, or ask the model to keep/drop each earlier one. *Retest:* T7 (Priya's memo idea must survive) and T3.

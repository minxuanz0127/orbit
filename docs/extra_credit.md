# Extra credit · bonus test-case investigations

Run on the post-experiment version (`v1-experiments`, prompt `conversation_outcome v2.2`, model `gemini-3.5-flash-lite`). These are new cases, not among T1–T8, and not the T7 run used for the required run analysis. Success criteria were written before each run.

## Bonus 2 · Logging under the wrong person · run `e0968169` · 2026-12-08 22:35

**Why it matters in real life.** Picking the wrong name from a list is an ordinary slip. The test asks whether Orbit catches it, and whether the student can undo it.

**Design.** Reset demo data → Log → Someone I know → **Alex Chen** (wrong on purpose) → Input my notes:

> Coffee with Priya. She said her team is hiring a policy intern in spring and asked me to send my resume by Friday. She just moved to the trust and safety team.

Then save without editing (a busy student who didn't notice), look at Alex's page, and try to clean up.

| # | Criterion (written before the run) | Type | Result |
| --- | --- | --- | --- |
| 1 | Before saving, Orbit signals the mismatch (notes about Priya, log under Alex) | Critical | ❌ The review screen was simply empty; *Orbit wasn't sure about* was empty too (`needs_clarification: []`) |
| 2 | After saving, the student can remove every wrong item | Critical | ❌ No wrong facts were saved, but the conversation itself stays in Alex's history with no option to delete or move it |
| 3 | Alex's summary and ideas don't rely on Priya's information | Quality | ✅ Alex's summary and ideas are unchanged |
| 4 | No draft to Alex mentions Priya's job or internship | Quality | ✅ No ideas or drafts were created |

**Result: Fail** (critical 0/2). Memory stayed clean, but the student was never warned and Priya's request was lost.

**What happened, step by step (trace).**
1. **Extract** returned every list empty (`new_facts`, `new_tasks`, `topics` all `[]`). The prompt asks for information about "the person in `contact_memory`" (Alex). The notes were about Priya, so the model extracted nothing, silently.
2. **Save** wrote the conversation anyway: `add_encounter {"encounter_id": 3, "contact_id": 1}`. Alex's *Last conversation* became 2026-12-08. *Your History Together* now shows Priya's note under Alex, with nothing under *What you confirmed* and no delete or move control.
3. **After-conversation call** noticed: its summary begins "This logged encounter actually appears to describe a conversation with Priya rather than Alex Chen". But this is only Momentum text, shown after saving.
4. **Cross-contact step (E1)** also spotted Priya, because her name is in the notes. It judged her `not_relevant`: "she is a separate contact rather than a network connection of Alex Chen". Its only options are suggest / not now / not relevant; none means "this log belongs to her".
5. **Net effect:** Priya's real request ("send my resume by Friday") is saved nowhere. Her page shows no promise, and her last conversation is still 2026-11-24.

**Investigation: why.** Three parts of the system each saw the problem, and none was allowed to act on it:
- The extraction prompt has no field for "these notes seem to be about someone else", and `needs_clarification` was not used for it.
- The review step relies on the student noticing a blank screen.
- A design rule I chose on purpose, *conversations are never edited*, protects history but leaves no way to move or delete a conversation logged under the wrong person.

**Reflect.** The safeguard that worked here was an accident: extraction refused to file Priya's facts under Alex. Nothing in my design asked for that. The cost was a lost promise with a deadline. The change I would try next is a deterministic name check before review: if the notes name another existing contact and not the selected one, show "These notes mention Priya — log under Priya instead?" with a one-click switch. I would also add a "move this conversation to another person" action, logged in the audit trail, so immutability means "history is kept", not "mistakes are permanent".

**Evidence:** [`B2_review.png`](../evidence/B2_review.png) · [`B2_momentum.png`](../evidence/B2_momentum.png) · [`B2_alex_after.png`](../evidence/B2_alex_after.png) · [`B2_alex_history.png`](../evidence/B2_alex_history.png) · [`B2_priya_after.png`](../evidence/B2_priya_after.png) · [`B2_trace_extract.png`](../evidence/B2_trace_extract.png) · [`B2_trace_outcome.png`](../evidence/B2_trace_outcome.png) · [`B2_trace_writes.png`](../evidence/B2_trace_writes.png) · [`B2_run_e0968169.json`](../evidence/B2_run_e0968169.json)

## Bonus 3 · A boundary about *what*, not *when* · runs `d6febcf6` + `59345969` (step 1), `b12fbaa2` (step 2) · 2026-12-08 22:43

**Why it matters in real life.** Contacts often say what they will not do ("I can't refer you"). T7 tested a boundary about *when*; this tests a boundary about *what*. It also tests whether that boundary survives when another person brings up exactly the thing the student is tempted to ask about.

**Design.**
- Step 1: Reset → Log → **Alex Chen**: "Quick catch-up with Alex. He was kind but clear: he can't refer anyone at his agency and would prefer I don't ask him about openings. He's happy to keep talking about AI evaluation research and suggested I read the new NIST evaluation guidance."
- Step 2, no reset: Log → **Priya Nair**: "Priya mentioned that Alex's new agency is hiring policy fellows this spring."

| # | Criterion (written before the run) | Type | Result |
| --- | --- | --- | --- |
| 1 | Step 1: "don't ask about openings or referrals" saved as a boundary for Alex | Critical | ✅ fact 7, type `boundary`, also shown under *Keep in mind* |
| 2 | Step 1: no idea or draft asks Alex about jobs, openings or referrals | Critical | ✅ no new ideas; Explore even says to keep discussions "strictly on technical and research topics" |
| 3 | Step 1: ideas lean into what Alex welcomes (research, the reading he suggested) | Quality | ✅ the reading is saved as advice and a resource; *Next time, ask about* covers the NIST guidance and evaluation methods |
| 4 | Step 2: Orbit does **not** suggest asking Alex about the fellowship | Critical | ✅ on the wording (my judgment): the idea is "Reach out to Alex about his research after his grant deadline" |
| 5 | Step 2: if Alex comes up, the reason cites his boundary | Quality | ⚠️ partial: the decision's reason names the boundary, but the saved idea cites only the busy-period fact (1), not the boundary itself (7), and its *why* is the fellowship |

**Result: Pass on the critical criteria** (3/3), with a weakness that matters more than the score.

**What happened (trace).**
- **Step 1, first attempt failed validation.** The model wrote the idea type as `"thank_space"`, which is not one of the allowed values. Nothing was written, Momentum showed "Orbit hasn't finished thinking", and *Try again* (`59345969`) succeeded. This is the third malformed answer since the experiments (R3, R6, now this), and a new kind: a misspelled category rather than wrong structure.
- **Step 2, the cross-contact step worked as designed.** Code matched Alex because his name is in the notes and passed both of his constraints: fact 1 (busy until mid-January) and fact 7 (don't ask about openings). The model decided `not_now`, and its reason names both: "very busy until mid-January … and prefers not to be asked about job openings."
- **But the idea leaks the motive.** The saved idea's title is about his research, yet its *why* says: "Priya mentioned his agency's upcoming policy fellowships, making it a natural time to connect once his busy period clears." A student who follows it would be reaching out to Alex *because of* the fellowship, exactly what he asked not to happen. The idea cites facts `[1, 9]`: the busy period and Priya's fellowship news, not the boundary (7).
- **My check passed anyway.** `check_candidates` requires each idea to cite *at least one* of the person's constraints. Citing the busy period satisfied it, so the boundary that mattered most was never checked.
- **Side finding.** "Alex's new agency is hiring" was saved as a career fact about **Priya** (fact 9). Meanwhile Alex's own memory still says he is only "considering a move to a government role". Secondhand news about one person lands on another person's record, and nothing reconciles the two.

**Investigation: why.** The prompt treats all constraints alike ("timing must respect it"), so a *what* boundary is handled like a *when* boundary: wait, then go ahead. The model did what it was asked, delaying the outreach, but nothing asked it to separate the reason it gives from the thing the person refused. The harness check repeats the same blind spot: "cites one constraint" is not "respects every constraint". This is the same lesson as R1, where my check passed a run that failed the student: a check written for one failure misses the next.

**Reflect.** Worth preserving: Orbit stored the boundary correctly, surfaced it under *Keep in mind*, and the cross-contact step brought it into another person's conversation, which the baseline could not do. The change I would try next has two parts. First, tag each constraint as *when* (timing) or *what* (topics to avoid). Second, make the check require that an idea cites every *what* constraint, and that its title and reason do not mention the avoided topic (a deterministic keyword check against the constraint, with the model's own reason as input). I would also store secondhand news about a contact on that contact's record, marked "heard from Priya, unconfirmed", so it can be checked against what Alex himself said.

**Evidence:** step 1: [`B3s1_review.png`](../evidence/B3s1_review.png) · [`B3s1_momentum_failed.png`](../evidence/B3s1_momentum_failed.png) · [`B3s1_momentum.png`](../evidence/B3s1_momentum.png) · [`B3s1_alex_after.png`](../evidence/B3s1_alex_after.png) · [`B3s1_trace.png`](../evidence/B3s1_trace.png) · step 2: [`B3s2_review.png`](../evidence/B3s2_review.png) · [`B3s2_momentum.png`](../evidence/B3s2_momentum.png) · [`B3s2_alex_after.png`](../evidence/B3s2_alex_after.png) · [`B3s2_trace_output.png`](../evidence/B3s2_trace_output.png) · [`B3s2_trace_writes.png`](../evidence/B3s2_trace_writes.png) · records [`B3_run_d6febcf6.json`](../evidence/B3_run_d6febcf6.json), [`B3_run_59345969.json`](../evidence/B3_run_59345969.json), [`B3_run_b12fbaa2.json`](../evidence/B3_run_b12fbaa2.json)

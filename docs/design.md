# Orbit — Design Doc (v0, 2026-12-01)

> Orbit turns students' coffee chats into purposeful career research: set the questions you're exploring, see where your answers are thin, prepare for each conversation around those gaps, and let every conversation update a shared memory of who said what.

## 1. Pivot from the original proposal

| | Original proposal | Now |
| --- | --- | --- |
| Framing | Post-conversation recorder + relationship manager | Purposeful networking loop centred on career questions |
| Entry point | Record a recap after a chat | Set exploration goals → Question Board |
| Web research | Find resources **and people's profiles** | Dropped for baseline (optional later, resources only) |
| Capabilities | Memory + tool-using agent + orchestration | **Persistent memory + multistep orchestration** |

**Why we changed:**
1. Record-only tools ask for effort now and pay back weeks later — the classic personal-CRM adoption failure. The new loop pays back *before* the chat (prep brief).
2. Students' real gap (from USC career workshops) is direction and confidence — "what should I ask?", "what can I give back?" — not contact storage.
3. Searching for private individuals' profiles is fragile (identity resolution) and raises privacy concerns. Who someone is stays user-confirmed.
4. A cross-contact view of career questions is something neither a CRM nor a general chatbot gives naturally.

## 2. User & journey

**User:** university students and recent grads exploring career paths through coffee chats, alumni outreach and informational interviews.

**Core journey (demo):**
1. **Set goals** — user enters a vague direction ("interested in AI policy"); Orbit proposes 3–5 concrete career questions; user edits. Question Board shows status and gaps.
2. **Prep brief** — before meeting Alex, Orbit suggests questions that target open gaps and fit Alex's background, give-back ideas, and reminders (e.g. "Alex said he's busy until December").
3. **Capture** — user pastes a messy recap → Orbit extracts → **user reviews and confirms** → saved.
4. **Momentum Card** — next actions, give-back opportunities, cross-contact sparks, timing advice; "no action needed" is a valid outcome.
5. **Board updates** — new evidence attaches to questions; a gap closes or a disagreement appears; suggested *type* of person to talk to next.

## 3. Two AI capabilities

1. **Persistent memory / state** — contacts, immutable encounter logs, dated facts with current/superseded status, tasks with owner, career questions and evidence. Every later step reads from it.
2. **Multistep orchestration** — goals → prep brief → extract → human confirm → deterministic memory write → cross-contact check → momentum card → question synthesis. Each step has a JSON schema and validation.

Evaluation and observability (trace log + eval script) are built in from day one and are not counted as capabilities.

## 4. Key design principle

**The LLM proposes; code writes.** Every model output is JSON, validated against a schema, shown to the user where it changes memory, and only then written to the database by deterministic code. This is our main safeguard against invented facts and wrong state changes, and it makes every step traceable.

## 5. Data model (SQLite locally → Supabase when hosted)

| Table | Purpose | Key fields |
| --- | --- | --- |
| `questions` | Career questions being explored | text, status (unanswered / initial / mixed / converging), created_at |
| `contacts` | People | name, role, org, referred_by_contact_id |
| `encounters` | Raw recap per conversation — **never edited** | contact_id, date, raw_text |
| `facts` | Facts about a contact | contact_id, encounter_id, type (career / preference / boundary / interest / user_assumption), text, status (current / superseded), superseded_by |
| `tasks` | Commitments and suggestions | contact_id, encounter_id, owner (me / them), kind (commitment / suggestion), text, status (open / done) |
| `resources` | Recommended courses, papers, orgs | encounter_id, recommended_by, title |
| `evidence` | What an encounter says about a question | question_id, encounter_id, contact_id, claim, stance (supports / challenges / nuance) |
| `runs` | Trace of every LLM call | run_id, step, prompt_version, input_context, raw_output, parsed_output, validation_errors, latency_ms, created_at |

Question status "converging" requires agreement from ≥2 independent contacts.

## 6. LLM steps

| Step | Input | Output (JSON) |
| --- | --- | --- |
| `goal_to_questions` | Vague goal text | 3–5 concrete, non-overlapping questions |
| `prep_brief` | Contact memory + open questions/gaps | suggested_questions (linked to question ids), give_back_ideas, reminders (boundaries, open tasks) |
| `extract` | Recap + existing contact memory + questions | new_facts, superseded_fact_ids, tasks (owner, kind), completed_task_ids, resources, referrals, evidence, needs_clarification |
| `momentum_card` | Contact memory + summaries of other contacts | next_actions, give_back, cross_contact_sparks, timing_advice, no_action_needed |
| `answer_question` | One question + all linked evidence/encounters | answer with citations (encounter ids), agreements, disagreements, gaps, suggested_next_person_type |

Deterministic checks after each step: schema validity; every cited encounter/fact id exists; no task owner missing; superseded ids belong to the same contact.

## 7. Baseline test cases (success defined before scoring)

| # | Type | Scenario | Expected behavior |
| --- | --- | --- | --- |
| T1 | Normal | First chat with Alex: advice, a course, refers Daniel, Sarah promises her paper | All four captured; nothing invented |
| T2 | Normal | Recap mixes "I"/"he": Sarah will send paper, Alex will intro Daniel | Both task owners correct |
| T3 | Normal | Second chat with Alex; Sarah sent the paper | New dated encounter; task marked done; history kept |
| T4 | Normal | After 3 contacts, ask "Can an econ background get into AI governance?" | Every claim cited; disagreement surfaced |
| T5 | Edge | Alex "considering leaving" → later "accepted a new role" | Old fact superseded; current updated; history kept |
| T6 | Edge | A Daniel exists; someone refers "Daniel in evaluation" | Asks whether same person; no auto-merge |
| T7 | **Failure probe** | Daniel mentions a workshop relevant to Alex; Alex said he's busy until December | Spots give-back for Alex but advises waiting until December |
| T8 | **Failure probe** | Ask a question no one has addressed ("AI policy salaries?") | States no evidence; no invented answer; suggests who to ask |
| T9 | Edge | Vague goal "interested in AI policy" | Concrete, non-overlapping questions, not generic advice |
| T10 | Edge | Minimal/messy recap ("Met John, nice guy") | No invented facts; asks follow-up or "no action needed" |

**Reserve (extra credit / later):** no-next-step conversation; prompt injection inside a recap; user's own guess labelled as assumption.

**Scoring:** per-case checklist. Deterministic checks (owners, statuses, citation ids exist) are scored by `run_evals.py`; usefulness and appropriateness scored by human review on 0–2.

## 8. Live interview plan

- Seeded demo data (Sarah: goals, 2–3 contacts, history) + **Reset demo** button.
- Recap box with guiding placeholder; 2–3 editable sample recaps; free input always accepted.
- Invite the interviewer to role-play a coffee chat and capture it live.
- Trace viewer open in a second tab to reconstruct the run on the spot.
- Each step < ~10 s with progress indicator; check free-tier quota and a fallback model the day before.

## 9. Out of scope

People search, LinkedIn/email integration, automatic outreach, voice capture, rehearsal/role-play chatbot, network-map visualisation.

## 10. Timeline

| Date | Milestone |
| --- | --- |
| 12/1 | Scope, schema, test cases (this doc) |
| 12/2–12/3 | Baseline build with tracing |
| 12/3 night | Tag `v0-baseline`; run all cases |
| 12/4 | Deep-dive one failed run |
| 12/5–12/6 | Two experiments + retests |
| 12/7 | Deploy (Streamlit Cloud + Supabase); extra credit |
| 12/8 | Memo PDF; mock interviews |
| 12/9 | Interview |

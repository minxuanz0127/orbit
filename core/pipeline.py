"""Orchestration.

Log a conversation:
  notes OR answers to Orbit's questions
    -> extract (LLM)                         proposes structured updates
    -> missing-info check (code)             asks only about what the notes didn't cover
    -> review (user edits / removes / adds)  nothing is saved before this
    -> apply_extraction (code)               writes structured records — the source of truth
    -> conversation_outcome (LLM)            Momentum snapshot for this conversation + relationship summary
                                             + optional suggestions

Lightweight state changes (task done, referral status, tags) never call the model; they bump the contact's
memory_version so the cached relationship summary shows as out of date until refreshed.
Fact corrections/updates/removals flag dependent AI output for review and refresh the summary (one small call).
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from . import db, llm, prompts as P
from .schemas import ConversationOutcome, Extraction, RelationshipSummary, RelationshipUpdate


def today() -> str:
    return date.today().isoformat()


def first_name(contact: dict) -> str:
    return contact["name"].split()[0]


# ---------- input: two ways in ----------
def interview_questions(contact: dict, plan: str = "") -> list[str]:
    """'Ask me' mode. Fixed template + the student's own plan — no model call needed."""
    n = first_name(contact)
    qs = [f"What advice or insight from {n} stuck with you?"]
    if plan.strip():
        qs.append(f"You wanted to ask: “{plan.strip()}” What did {n} say?")
    qs += [
        f"Did {n} recommend anything (a course, event, paper) or anyone to talk to?",
        "Did either of you promise to do something?",
        f"What is {n} working on or excited about right now? Anything worth remembering, like a busy period or how they like to be contacted?",
    ]
    return qs


def missing_questions(ex: Extraction, contact: dict) -> list[str]:
    """'I have notes' mode: ask only about what the notes didn't cover. Deterministic — no model call."""
    n = first_name(contact)
    qs = []
    if not any(t.kind == "commitment" for t in ex.new_tasks):
        qs.append("Did either of you promise to do something?")
    if not any(f.type in ("interest", "career", "boundary", "preference") for f in ex.new_facts):
        qs.append(f"What is {n} working on or excited about right now? Any busy period or contact preference?")
    if not ex.resources and not ex.referrals:
        qs.append(f"Did {n} recommend anything or anyone?")
    return qs[:3]


def qa_to_text(questions: list[str], answers: list[str]) -> str:
    return "\n".join(f"Q: {q}\nA: {a.strip()}" for q, a in zip(questions, answers) if a.strip())


# ---------- extraction ----------
def extract(contact_id: int, encounter_date: str, notes: str, run_id: str | None = None):
    payload = {
        "today": today(),
        "encounter_date": encounter_date,
        "contact_memory": db.contact_memory(contact_id),
        "career_questions": [{"id": q["id"], "text": q["text"]} for q in db.list_questions()],
        "other_known_contacts": [{"id": c["id"], "name": c["name"], "role": c["role"], "org": c["org"]}
                                 for c in db.list_contacts() if c["id"] != contact_id],
        "notes": notes,
    }
    return llm.call("extract", P.EXTRACT_V, P.SYSTEM, P.EXTRACT, payload, Extraction, run_id)


def merge(a: Extraction, b: Extraction) -> Extraction:
    return Extraction(
        contact_updates={"role": b.contact_updates.role or a.contact_updates.role,
                         "org": b.contact_updates.org or a.contact_updates.org},
        career_tags=list(dict.fromkeys(a.career_tags + b.career_tags)),
        topics=a.topics + b.topics,
        open_threads=a.open_threads + b.open_threads,
        new_facts=a.new_facts + b.new_facts,
        superseded_fact_ids=list(dict.fromkeys(a.superseded_fact_ids + b.superseded_fact_ids)),
        new_tasks=a.new_tasks + b.new_tasks,
        completed_task_ids=list(dict.fromkeys(a.completed_task_ids + b.completed_task_ids)),
        resources=a.resources + b.resources,
        referrals=a.referrals + b.referrals,
        evidence=a.evidence + b.evidence,
        needs_clarification=a.needs_clarification + b.needs_clarification,
    )


def validate_extraction(contact_id: int, ex: Extraction) -> list[str]:
    """Deterministic checks: ids the model refers to must exist and belong to this contact."""
    problems = []
    fact_ids = {f["id"] for f in db.list_facts(contact_id)}
    task_ids = {t["id"] for t in db.list_tasks(contact_id, "open")}
    q_ids = {q["id"] for q in db.list_questions()}
    for fid in ex.superseded_fact_ids:
        if fid not in fact_ids:
            problems.append(f"superseded_fact_id {fid} is not a current fact of this contact")
    for tid in ex.completed_task_ids:
        if tid not in task_ids:
            problems.append(f"completed_task_id {tid} is not an open task of this contact")
    for ev in ex.evidence:
        if ev.question_id not in q_ids:
            problems.append(f"evidence question_id {ev.question_id} does not exist")
    return problems


def apply_extraction(contact_id: int, encounter_date: str, raw_text: str, ex: Extraction, run_id: str) -> int:
    """Write a user-confirmed (and possibly user-edited) extraction. Invalid ids are skipped."""
    eid = db.add_encounter(contact_id, encounter_date, raw_text, run_id, extracted=ex.model_dump())
    db.update_profile(contact_id, role=ex.contact_updates.role or None, org=ex.contact_updates.org or None, run_id=run_id)
    if ex.career_tags:
        db.add_tags(contact_id, ex.career_tags, run_id)
    if db.get_contact(contact_id).get("status") != "connected":
        db.set_contact_status(contact_id, "connected", run_id)   # a logged conversation means you've connected

    new_fact_ids = [db.add_fact(contact_id, eid, f.type, f.text, run_id) for f in ex.new_facts]
    for t in ex.open_threads:
        db.add_fact(contact_id, eid, "open_thread", t, run_id)
    valid = {f["id"] for f in db.list_facts(contact_id)} - set(new_fact_ids)
    for fid in ex.superseded_fact_ids:
        if fid in valid:
            db.supersede_fact(fid, new_fact_ids[0] if new_fact_ids else None, run_id)

    open_tasks = {t["id"] for t in db.list_tasks(contact_id, "open")}
    for tid in ex.completed_task_ids:
        if tid in open_tasks:
            db.set_task_status(tid, "done", run_id)
    for t in ex.new_tasks:
        db.add_task(contact_id, eid, t.owner, t.kind, t.text, run_id)
    for r in ex.resources:
        db.add_resource(eid, contact_id, r.title, r.note, run_id)

    q_ids = {q["id"] for q in db.list_questions()}
    for ev in ex.evidence:
        if ev.question_id in q_ids:
            db.add_evidence(ev.question_id, eid, contact_id, ev.claim, ev.stance, run_id)

    # people they recommended become referrals of this conversation — NOT contacts
    for ref in ex.referrals:
        db.add_referral(contact_id, eid, ref.name, ref.context, run_id)
    return eid


# ---------- AI views over memory ----------
def _payload(contact_id: int, **extra) -> dict:
    return {"today": today(), **extra, "contact_memory": db.contact_memory(contact_id),
            "other_contacts": db.other_contacts_summary(exclude_id=contact_id),
            "career_questions": [{"id": q["id"], "text": q["text"]} for q in db.list_questions()]}


CONSTRAINT_TYPES = ("boundary", "preference")


def connection_candidates(contact_id: int, encounter_id: int) -> list[dict]:
    """E1 (deterministic): other contacts this conversation may matter to.
    Match if one of their career tags appears in the new notes, or their name is mentioned."""
    enc = db.get_encounter(encounter_id)
    ex = {k: v for k, v in (enc.get("extracted") or {}).items() if k not in ("career_tags", "contact_updates")}
    # match on what was said (notes + extracted content), not on the tags Orbit gave this person
    text = " ".join([enc["raw_text"], json.dumps(ex, ensure_ascii=False)]).lower()
    out = []
    for c in db.list_contacts():
        if c["id"] == contact_id:
            continue
        matched = [f"career tag '{t}' appears in the notes" for t in db.tag_list(c) if t and t.lower() in text]
        first = c["name"].split()[0].lower()
        if c["name"].lower() in text or re.search(rf"\b{re.escape(first)}\b", text):
            matched.append("named in the notes")
        if not matched:
            continue
        facts = db.list_facts(c["id"])
        out.append({"name": c["name"], "role": c["role"], "org": c["org"], "matched_on": matched,
                    "constraints": [{"id": f["id"], "text": f["text"]} for f in facts if f["type"] in CONSTRAINT_TYPES],
                    "facts": [{"id": f["id"], "type": f["type"], "text": f["text"]} for f in facts
                              if f["type"] not in CONSTRAINT_TYPES]})
    return out


def merge_candidate_suggestions(out) -> list:
    """E1 (deterministic): a decision carries its own suggestion; code moves it into the suggestion list, pinned
    to that person. v2.2: if the model ALSO wrote a suggestion for that person, the decision's version wins,
    because it is the one reasoned against their constraints (R3: the loose copy dropped the busy-period citation)."""
    items = list(out.suggestions)
    for d in out.candidate_decisions:
        if d.decision in ("suggest", "not_now") and d.suggestion:
            items = [s for s in items if s.with_person.lower() != d.name.lower()]
            items.append(d.suggestion.model_copy(update={"with_person": d.name}))
    return items


def check_candidates(candidates: list[dict], out, run_id: str, suggestions=None) -> dict:
    """E1 (deterministic check after the model call): every candidate got a decision, and any suggestion to a
    candidate with a constraint cites that constraint. Logged to the run so failures are visible in the trace."""
    suggestions = out.suggestions if suggestions is None else suggestions
    decided = {d.name.lower() for d in out.candidate_decisions}
    missing = [c["name"] for c in candidates if c["name"].lower() not in decided]
    suggested_for = {sg.with_person.lower() for sg in suggestions}
    # v2.1: a decision to act must reach the student as a suggestion (R1 passed the check without one)
    no_action = [d.name for d in out.candidate_decisions
                 if d.decision in ("suggest", "not_now") and d.name.lower() not in suggested_for]
    uncited = []
    for c in candidates:
        cids = {k["id"] for k in c["constraints"]}
        for sg in suggestions:
            if sg.with_person.lower() == c["name"].lower() and cids and not cids & set(sg.based_on_fact_ids):
                uncited.append({"person": c["name"], "suggestion": sg.title, "constraint_ids": sorted(cids)})
    result = {"candidates": [c["name"] for c in candidates],
              "decisions": [d.model_dump() for d in out.candidate_decisions],
              "missing_decisions": missing, "decision_without_suggestion": no_action,
              "constraint_not_cited": uncited, "passed": not missing and not no_action and not uncited}
    db.log_check(run_id, "check_candidates", result)
    return result


def conversation_outcome(contact_id: int, encounter_id: int, run_id: str):
    """After saving a conversation: Momentum snapshot + relationship summary + suggestions (one model call).
    E1: code finds connection candidates and checks the model decided on each.
    E2: only suggestions the model marks as outdated are retired (an empty answer retires nothing)."""
    version = db.memory_version(contact_id)
    candidates = connection_candidates(contact_id, encounter_id)
    out, rid, err = llm.call("conversation_outcome", P.CONVERSATION_OUTCOME_V, P.SYSTEM, P.CONVERSATION_OUTCOME,
                             _payload(contact_id, just_logged_encounter_id=encounter_id,
                                      connection_candidates=candidates), ConversationOutcome, run_id)
    if out:
        db.save_insights(encounter_id, contact_id, rid, out.understanding, out.ideas, out.gaps, out.ways_to_continue,
                         [u.model_dump() for u in out.question_updates], out.no_action_needed)
        db.save_connection_state(contact_id, out.summary, out.keep_in_mind, rid, version)
        db.retire_suggestion_ids(contact_id, out.replaced_suggestion_ids, rid)
        items = merge_candidate_suggestions(out)
        save_suggestions(contact_id, items, rid, encounter_id)
        if candidates:
            check_candidates(candidates, out, rid, items)
    return out, rid, err


def refresh_summary(contact_id: int):
    """After a correction / addition / update: rewrite only the relationship summary (small call)."""
    version = db.memory_version(contact_id)
    out, rid, err = llm.call("relationship_summary", P.RELATIONSHIP_SUMMARY_V, P.SYSTEM, P.RELATIONSHIP_SUMMARY,
                             _payload(contact_id), RelationshipSummary)
    if out:
        db.save_connection_state(contact_id, out.summary, out.keep_in_mind, rid, version)
    return out, rid, err


def refresh_suggestions(contact_id: int):
    """User-requested: rewrite summary and suggestions from current memory. Saved suggestions are kept."""
    version = db.memory_version(contact_id)
    out, rid, err = llm.call("relationship_update", P.RELATIONSHIP_UPDATE_V, P.SYSTEM, P.RELATIONSHIP_UPDATE,
                             _payload(contact_id), RelationshipUpdate)
    if out:
        db.save_connection_state(contact_id, out.summary, out.keep_in_mind, rid, version)
        db.retire_suggestions(contact_id, rid)
        save_suggestions(contact_id, out.suggestions, rid, None)
    return out, rid, err


def save_suggestions(contact_id: int, items, run_id: str, encounter_id) -> None:
    """Deterministic write: resolve people by name, keep only fact ids that exist, sort by priority."""
    for it in sorted(items, key=lambda x: x.priority):
        person = db.find_contact_by_name(it.with_person) if it.with_person else None
        # fact ids must belong to the person the suggestion is about (a give_back to Alex cites Alex's facts)
        fact_ids = {f["id"] for f in db.list_facts(contact_id)} | ({f["id"] for f in db.list_facts(person["id"])} if person else set())
        due = (date.today() + timedelta(days=it.due_in_days)).isoformat() if it.due_in_days is not None else None
        db.add_followup(
            contact_id=person["id"] if person else contact_id, kind=it.kind, title=it.title, why=it.why,
            due_date=due, timing_label=it.timing_label, draft=it.draft, source_contact_id=contact_id,
            encounter_id=encounter_id, run_id=run_id,
            based_on_fact_ids=[i for i in it.based_on_fact_ids if i in fact_ids],
        )

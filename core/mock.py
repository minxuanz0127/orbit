"""Canned responses used when no API key is set (ORBIT_MOCK=1).
Only for clicking through the UI offline and for tests of the data flow — never for evaluation."""


def mock_response(step: str, payload: dict) -> dict:
    if step == "extract":
        return {"contact_updates": {"role": None, "org": None}, "career_tags": ["[mock] field"],
                "topics": ["[mock] topic"], "open_threads": [],
                "new_facts": [{"type": "other", "text": "[mock] " + payload["notes"][:80]}],
                "superseded_fact_ids": [], "new_tasks": [{"owner": "me", "kind": "commitment", "text": "[mock] promise"}],
                "completed_task_ids": [], "resources": [], "referrals": [], "evidence": [], "needs_clarification": []}
    mem = payload.get("contact_memory", {})
    name = mem.get("contact", {}).get("name", "them")
    facts = [f["id"] for f in mem.get("current_facts", [])][:1]
    base = {"summary": f"[mock] {len(mem.get('encounters', []))} conversation(s) with {name}.", "keep_in_mind": []}
    sugg = {"suggestions": [{"kind": "thank_you", "with_person": name, "title": f"[mock] Thank {name}", "why": "[mock]",
                             "priority": 1, "timing_label": "In the next day or two", "due_in_days": None,
                             "draft": "[mock] Thanks!", "based_on_fact_ids": facts}],
            "no_action_needed": False}
    if step == "relationship_summary":
        return base
    if step == "relationship_update":
        return {**base, **sugg}
    if step == "conversation_outcome":
        return {**base, **sugg, "understanding": "[mock] understanding", "ideas": ["[mock] idea"], "gaps": [],
                "ways_to_continue": [], "question_updates": []}
    raise ValueError(step)

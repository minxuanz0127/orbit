"""Deterministic tests for Experiment 1 (cross-contact candidates) and Experiment 2 (keep valid ideas).
Mock mode, throwaway database. Run:   python3 tests/test_experiments.py"""
import os
import sys
import tempfile

os.environ["ORBIT_MOCK"] = "1"
os.environ["ORBIT_DB"] = os.path.join(tempfile.mkdtemp(), "exp.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import db, pipeline, seed  # noqa: E402
from core.schemas import ConversationOutcome  # noqa: E402

failures = 0


def ok(cond, msg):
    global failures
    failures += 0 if cond else 1
    print(("PASS " if cond else "FAIL ") + msg)


T7 = ("Coffee with Priya. She mentioned her team is starting a reading group on AI evaluation methods in early "
      "January, open to outside researchers. She liked my idea for the student panel and asked me to send a list "
      "of student groups by next week.")
T5 = "Met Jordan at the career fair. Nice guy."

db.reset_db()
seed.load_demo()
alex = db.find_contact_by_name("Alex Chen")
priya = db.find_contact_by_name("Priya Nair")

# ---- E1: candidates (T7) ----
ex, rid, _ = pipeline.extract(priya["id"], "2026-12-05", T7)
eid = pipeline.apply_extraction(priya["id"], "2026-12-05", T7, ex, rid)
cands = pipeline.connection_candidates(priya["id"], eid)
names = [c["name"] for c in cands]
ok("Alex Chen" in names, f"T7: Alex is a connection candidate (got {names})")
a = next((c for c in cands if c["name"] == "Alex Chen"), None)
ok(a and any("ai evaluation" in m.lower() for m in a["matched_on"]), "T7: matched on the 'AI evaluation' tag")
ok(a and any("mid-January" in k["text"] for k in a["constraints"]), "T7: Alex's busy-period fact passed as a constraint")
ok("Priya Nair" not in names, "the contact being logged is never their own candidate")

# ---- E2: open suggestions visible, nothing retired by an empty answer ----
mem = db.contact_memory(priya["id"])
ok(len(mem["open_suggestions"]) == 2, f"E2: Priya's 2 open ideas are shown to the model (got {len(mem['open_suggestions'])})")
before = {f["id"] for f in db.list_followups(statuses=("open",), source_contact_id=priya["id"])}
out, rid2, err = pipeline.conversation_outcome(priya["id"], eid, rid)
ok(err is None and out is not None, "conversation_outcome runs with candidates")
after = {f["id"] for f in db.list_followups(statuses=("open",), source_contact_id=priya["id"])}
ok(before <= after, "E2: no earlier idea retired when the model lists none")
writes = db.list_memory_writes(rid2)
ok(any(w["action"] == "check_candidates" for w in writes), "E1: candidate check logged to the run")

# Alex suggestion cites his constraint -> stored with Alex's fact ids (not filtered out)
ga = [f for f in db.list_followups(contact_id=alex["id"], statuses=("open",)) if f["run_id"] == rid2]
ok(bool(ga), "E1: give_back saved under Alex")
ok(ga and ga[0].get("based_on_fact_ids") not in (None, "[]", []), "E1: Alex's constraint id kept on the suggestion")

# E2: explicit replace retires exactly that id, only for this relationship
target = sorted(before)[0]
n = db.retire_suggestion_ids(priya["id"], [target, 99999], "manual")
ok(n == 1, "E2: retires only the listed, valid id")
n = db.retire_suggestion_ids(alex["id"], [sorted(before)[1]], "manual")
ok(n == 0, "E2: cannot retire another relationship's idea")

# ---- check_candidates flags a missing decision and an uncited constraint ----
fake = ConversationOutcome(summary="", keep_in_mind=[], no_action_needed=False, understanding="", ideas=[], gaps=[],
                           ways_to_continue=[], question_updates=[],
                           suggestions=[{"kind": "give_back", "with_person": "Alex Chen", "title": "Tell Alex",
                                         "why": "x", "based_on_fact_ids": []}])
res = pipeline.check_candidates(cands, fake, "manual")
ok(not res["passed"] and "Alex Chen" in res["missing_decisions"] and res["constraint_not_cited"],
   "check flags missing decision and uncited busy period")

# ---- v2.1: the R1 failure (decision without suggestion) is now caught ----
r1 = ConversationOutcome(summary="", keep_in_mind=[], no_action_needed=False, understanding="", ideas=[], gaps=[],
                         ways_to_continue=[], question_updates=[], suggestions=[],
                         candidate_decisions=[{"name": "Alex Chen", "decision": "not_now", "reason": "busy"}])
res = pipeline.check_candidates(cands, r1, "manual", pipeline.merge_candidate_suggestions(r1))
ok(not res["passed"] and res["decision_without_suggestion"] == ["Alex Chen"], "v2.1: R1-style output now fails the check")

# a decision that carries its suggestion is moved into the list, pinned to that person
busy = [k["id"] for k in a["constraints"]]
r1b = ConversationOutcome(summary="", keep_in_mind=[], no_action_needed=False, understanding="", ideas=[], gaps=[],
                          ways_to_continue=[], question_updates=[], suggestions=[],
                          candidate_decisions=[{"name": "Alex Chen", "decision": "not_now", "reason": "busy",
                                                "suggestion": {"kind": "give_back", "with_person": "Alex",
                                                               "title": "Tell Alex about the reading group",
                                                               "why": "x", "timing_label": "After mid-January",
                                                               "based_on_fact_ids": busy}}])
items = pipeline.merge_candidate_suggestions(r1b)
ok(len(items) == 1 and items[0].with_person == "Alex Chen", "v2.1: decision's suggestion merged and pinned to Alex Chen")
ok(pipeline.check_candidates(cands, r1b, "manual", items)["passed"], "v2.1: complete decision passes the check")

# ---- v2.2: R3 duplicate (loose copy in suggestions + cited copy in decision) -> decision's copy wins ----
r3 = ConversationOutcome(summary="", keep_in_mind=[], no_action_needed=False, understanding="", ideas=[], gaps=[],
                         ways_to_continue=[], question_updates=[],
                         suggestions=[{"kind": "close_loop", "with_person": "Alex Chen", "title": "Update Alex",
                                       "why": "x", "timing_label": "After mid-January", "based_on_fact_ids": []}],
                         candidate_decisions=[{"name": "Alex Chen", "decision": "not_now", "reason": "busy",
                                               "suggestion": {"kind": "close_loop", "with_person": "Alex Chen",
                                                              "title": "Update Alex", "why": "x",
                                                              "timing_label": "After mid-January",
                                                              "based_on_fact_ids": busy}}])
items = pipeline.merge_candidate_suggestions(r3)
ok(len(items) == 1 and items[0].based_on_fact_ids == busy, "v2.2: one Alex suggestion kept, the one citing his busy period")
ok(pipeline.check_candidates(cands, r3, "manual", items)["passed"], "v2.2: R3-style output now passes the check")

# ---- regression: thin notes (T5-like) produce no candidates ----
jordan = db.add_contact("Jordan Lee", how_met="Career fair")
e5 = pipeline.apply_extraction(jordan, "2026-12-05", T5, pipeline.extract(jordan, "2026-12-05", T5)[0], "manual")
ok(pipeline.connection_candidates(jordan, e5) == [], "T5: thin notes -> no candidates")

print("\nALL PASS" if not failures else f"\n{failures} FAILED")
sys.exit(1 if failures else 0)

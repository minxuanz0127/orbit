"""End-to-end data-flow test of the Alex -> Daniel scenario, in mock mode (no API key, no network).
Run from the project folder:   python3 tests/test_scenario.py
It uses a throwaway database and never touches data/orbit.db."""
import os
import sys
import tempfile

os.environ["ORBIT_MOCK"] = "1"
os.environ["ORBIT_DB"] = os.path.join(tempfile.mkdtemp(), "scenario.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import db, pipeline  # noqa: E402
from core.schemas import Extraction  # noqa: E402

failures = 0


def ok(cond, msg):
    global failures
    failures += 0 if cond else 1
    print(("PASS " if cond else "FAIL ") + msg)


def E(**kw):
    base = dict(contact_updates={"role": None, "org": None}, career_tags=[], topics=[], open_threads=[], new_facts=[],
                superseded_fact_ids=[], new_tasks=[], completed_task_ids=[], resources=[], referrals=[], evidence=[],
                needs_clarification=[])
    base.update(kw)
    return Extraction(**base)


db.reset_db()
q = db.add_question("Can an econ background get into AI governance?")

# 1. Alex: new person, conversation, user-edited extraction
alex = db.add_contact("Alex Chen", how_met="Coffee chat", status="contacted")
_, rid, err = pipeline.extract(alex, "2026-11-03", "notes about alex")
ok(err is None, "extract runs")
e1 = pipeline.apply_extraction(alex, "2026-11-03", "notes about alex", E(
    contact_updates={"role": "AI governance researcher", "org": "CRC"}, topics=["econ to AI gov"],
    new_facts=[{"type": "boundary", "text": "Busy until mid-January; prefers short emails"},
               {"type": "career", "text": "Considering a government role"}],
    new_tasks=[{"owner": "me", "kind": "commitment", "text": "Send Alex my paper"},
               {"owner": "me", "kind": "suggestion", "text": "Take the eval course"}],
    referrals=[{"name": "Daniel Okafor", "context": "Evals researcher Alex knows"}],
    evidence=[{"question_id": q, "claim": "Econ got him hired", "stance": "supports"}]), rid)
pipeline.conversation_outcome(alex, e1, rid)
ok(db.get_insights(e1) is not None, "Momentum snapshot saved")
ok(db.get_contact(alex)["status"] == "connected", "Alex is Connected")
ok([c["name"] for c in db.list_contacts()] == ["Alex Chen"], "Daniel is a referral, not a contact")

# 2. cross-page task sync
paper = db.list_tasks(encounter_id=e1, kind="commitment")[0]
n_runs = len(db.list_runs())
db.set_task_status(paper["id"], "done")
ok(db.list_tasks(encounter_id=e1, kind="commitment")[0]["status"] == "done", "Momentum shows promise done")
ok(db.list_tasks(alex, kind="commitment")[0]["status"] == "done", "My Network shows promise done")
ok(db.get_connection_state(alex)["stale"], "summary marked out of date")
ok(len(db.list_runs()) == n_runs, "no model call for a status change")

# 3. second conversation keeps history
gov = [f for f in db.list_facts(alex) if "government" in f["text"]][0]
rid2 = pipeline.llm.new_run_id()
e2 = pipeline.apply_extraction(alex, "2026-12-01", "second chat", E(
    new_facts=[{"type": "career", "text": "Accepted a government job"}], superseded_fact_ids=[gov["id"]]), rid2)
pipeline.conversation_outcome(alex, e2, rid2)
ok(len(db.list_encounters(alex)) == 2 and db.get_encounter(e1)["raw_text"] == "notes about alex", "history intact")
ok(any("Considering" in f["text"] for f in db.list_facts(alex, ("superseded",))), "old fact kept as history")
ok(db.get_insights(e1) is not None and db.get_insights(e2) is not None, "both Momentum snapshots exist")

# 4. correction flags dependent AI output
busy = [f for f in db.list_facts(alex) if f["type"] == "boundary"][0]
dep = db.add_followup(alex, "reconnect", "Check in after January", source_contact_id=alex, encounter_id=e2,
                      run_id="t", based_on_fact_ids=[busy["id"]])
db.correct_fact(busy["id"], "Busy until end of February")
ok([f for f in db.list_followups(alex) if f["id"] == dep][0]["needs_review"] == 1, "dependent suggestion needs review")
ok(db.get_insights(e1)["needs_review"] == 1, "source Momentum snapshot needs review")
pipeline.refresh_summary(alex)
ok(not db.get_connection_state(alex)["stale"], "summary refreshed")

# 5. referral progression
ref = db.list_referrals(referrer_id=alex)[0]
dan = db.promote_referral(ref["id"])
ok(db.list_referrals(referrer_id=alex)[0]["contact_status"] == "contacted", "Daniel Contacted")
rid3 = pipeline.llm.new_run_id()
e3 = pipeline.apply_extraction(dan, "2026-12-01", "daniel chat", E(new_facts=[{"type": "interest", "text": "Runs a workshop"}]), rid3)
r = db.list_referrals(referrer_id=alex)[0]
ok(r["contact_status"] == "connected", "Daniel Connected")
ok(db.referral_for_contact(dan)["referrer_name"] == "Alex Chen" and r["encounter_id"] == e1, "Alex -> Daniel link kept")

print(f"\n{'All checks passed' if not failures else f'{failures} check(s) failed'}")
sys.exit(1 if failures else 0)

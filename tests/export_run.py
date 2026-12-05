"""Export one run (model calls + memory writes + resulting state) from an Orbit database copy."""
import json, sqlite3, sys
db, rid, case, out = sys.argv[1:5]
c = sqlite3.connect(db); c.row_factory = sqlite3.Row
runs = [dict(r) for r in c.execute("select * from runs where run_id=? order by id", (rid,))]
for r in runs:
    for k in ("input_context", "parsed_output"):
        r[k] = json.loads(r[k]) if r[k] else None
writes = [dict(r) for r in c.execute("select action, detail, created_at from memory_writes where run_id=? order by id", (rid,))]
for w in writes:
    w["detail"] = json.loads(w["detail"])
enc_ids = [w["detail"]["encounter_id"] for w in writes if w["action"] == "add_encounter"]
enc = dict(c.execute("select * from encounters where id=?", (enc_ids[0],)).fetchone()) if enc_ids else None
cid = enc["contact_id"] if enc else None
state = {}
if cid:
    state = {
        "contact": dict(c.execute("select * from contacts where id=?", (cid,)).fetchone()),
        "facts": [dict(r) for r in c.execute("select id,type,text,status,source from facts where contact_id=? order by id", (cid,))],
        "tasks": [dict(r) for r in c.execute("select id,owner,kind,text,status from tasks where contact_id=? order by id", (cid,))],
        "suggestions": [dict(r) for r in c.execute("select id,contact_id,kind,title,status,run_id from followups where source_contact_id=? or contact_id=? order by id", (cid, cid))],
        "referrals": [dict(r) for r in c.execute("select * from referrals order by id")],
        "all_contacts": [dict(r) for r in c.execute("select id,name,status,referred_by_contact_id from contacts order by id")],
    }
json.dump({"case": case, "run_id": rid, "encounter": enc, "model_calls": runs, "memory_writes": writes,
           "state_after_save": state}, open(out, "w"), ensure_ascii=False, indent=2, default=str)
print("calls:", [(r["step"], r["model"], r["latency_ms"], bool(r["validation_errors"])) for r in runs])

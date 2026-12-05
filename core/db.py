"""SQLite memory layer for Orbit.

Design rules
- The LLM only *proposes* changes (validated JSON). All writes happen here, in deterministic code,
  after the user confirms.
- Structured records are the source of truth. AI text (encounter_insights, connection_state) is a cache
  that can be regenerated; deleting it loses no records.
- History is never overwritten: encounters are immutable, changed facts are superseded (not deleted),
  removed items are soft-deleted, every write is logged in memory_writes.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(os.environ.get("ORBIT_DB", Path(__file__).resolve().parent.parent / "data" / "orbit.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role TEXT,
    org TEXT,
    referred_by_contact_id INTEGER REFERENCES contacts(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS encounters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    date TEXT NOT NULL,
    raw_text TEXT NOT NULL,          -- never edited after insert
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    encounter_id INTEGER REFERENCES encounters(id),
    type TEXT NOT NULL,              -- career | preference | boundary | interest | personal | user_assumption | open_thread | other
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'current',   -- current | superseded | removed
    superseded_by INTEGER REFERENCES facts(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    encounter_id INTEGER REFERENCES encounters(id),
    owner TEXT NOT NULL,             -- me | them
    kind TEXT NOT NULL,              -- commitment (a promise) | suggestion (advice the person gave)
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',      -- open | done | dismissed
    created_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    encounter_id INTEGER REFERENCES encounters(id),
    recommended_by INTEGER REFERENCES contacts(id),
    title TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    encounter_id INTEGER NOT NULL REFERENCES encounters(id),
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    claim TEXT NOT NULL,
    stance TEXT NOT NULL,            -- supports | challenges | nuance
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS referrals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    referrer_contact_id INTEGER NOT NULL REFERENCES contacts(id),
    encounter_id INTEGER REFERENCES encounters(id),
    name TEXT NOT NULL,
    context TEXT,                    -- who they are / how the referral happened
    status TEXT NOT NULL DEFAULT 'suggested',  -- suggested | promoted | not_pursuing
    contact_id INTEGER REFERENCES contacts(id), -- set once promoted to a real contact
    created_at TEXT NOT NULL,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS followups (    -- AI-suggested next steps (never obligations)
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL REFERENCES contacts(id),   -- who the step is with
    source_contact_id INTEGER REFERENCES contacts(id),     -- whose relationship produced it
    encounter_id INTEGER REFERENCES encounters(id),        -- conversation that produced it (NULL = manual refresh)
    run_id TEXT,
    kind TEXT NOT NULL,              -- thank_you | acted_on_advice | close_loop | give_back | reconnect | other
    title TEXT NOT NULL,
    why TEXT,
    due_date TEXT,
    timing_label TEXT,
    draft TEXT,
    related_task_id INTEGER REFERENCES tasks(id),
    status TEXT NOT NULL DEFAULT 'open',      -- open | saved | done | dismissed | replaced
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS encounter_insights (   -- Momentum snapshot for one conversation
    encounter_id INTEGER PRIMARY KEY REFERENCES encounters(id),
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    run_id TEXT,
    understanding TEXT,
    ideas TEXT,                      -- JSON list
    gaps TEXT,                       -- JSON list
    ways_to_continue TEXT,           -- JSON list
    question_updates TEXT,           -- JSON list
    no_action_needed INTEGER DEFAULT 0,
    needs_review INTEGER DEFAULT 0,
    review_note TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS connection_state (     -- cached relationship summary (Where Things Stand)
    contact_id INTEGER PRIMARY KEY REFERENCES contacts(id),
    summary TEXT,
    keep_in_mind TEXT,               -- JSON list
    based_on_version INTEGER,
    run_id TEXT,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    run_id TEXT,
    card_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    date TEXT NOT NULL,
    plan TEXT,
    status TEXT NOT NULL DEFAULT 'planned',
    encounter_id INTEGER REFERENCES encounters(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    step TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    model TEXT,
    input_context TEXT,
    prompt TEXT,
    raw_output TEXT,
    parsed_output TEXT,
    validation_errors TEXT,
    latency_ms INTEGER,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memory_writes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT,
    action TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

# Columns added after v0. init_db adds any that are missing, after backing up the file.
MIGRATIONS = [
    ("contacts", "how_met", "TEXT"),
    ("contacts", "tags", "TEXT DEFAULT ''"),
    ("contacts", "status", "TEXT DEFAULT 'connected'"),       # contacted | connected
    ("contacts", "status_updated_at", "TEXT"),
    ("contacts", "memory_version", "INTEGER DEFAULT 0"),
    ("facts", "source", "TEXT DEFAULT 'conversation'"),       # conversation | user_added | impression
    ("facts", "edited_at", "TEXT"),
    ("tasks", "edited_at", "TEXT"),
    ("encounters", "extracted_json", "TEXT"),
    ("followups", "done_at", "TEXT"),
    ("followups", "needs_review", "INTEGER DEFAULT 0"),
    ("followups", "review_note", "TEXT"),
    ("followups", "based_on_fact_ids", "TEXT"),
]


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _missing_columns(c) -> list[tuple]:
    out = []
    for table, col, typ in MIGRATIONS:
        cols = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
        if cols and col not in cols:
            out.append((table, col, typ))
    return out


def init_db() -> str | None:
    """Create tables and migrate an older database in place. Returns the backup path if a migration ran."""
    backup = None
    if DB_PATH.exists():
        with connect() as c:
            needs = _missing_columns(c)
        if needs:
            backup = str(DB_PATH.with_name(f"orbit.backup-{datetime.now():%Y%m%d-%H%M%S}.db"))
            shutil.copy2(DB_PATH, backup)
    with connect() as c:
        c.executescript(SCHEMA)
        added = _missing_columns(c)
        for table, col, typ in added:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        if added:
            _migrate_data(c)
    return backup


def _migrate_data(c) -> None:
    """One-time data fixes for databases created before referrals and contact status existed."""
    # contacts without any logged conversation were only reached out to, not yet connected
    c.execute("UPDATE contacts SET status='contacted' WHERE id NOT IN (SELECT contact_id FROM encounters)")
    c.execute("UPDATE contacts SET status_updated_at=created_at WHERE status_updated_at IS NULL")
    # old referral links (contacts.referred_by) become referral records that are already promoted
    for r in c.execute("SELECT id, name, referred_by_contact_id, role, created_at FROM contacts "
                       "WHERE referred_by_contact_id IS NOT NULL").fetchall():
        exists = c.execute("SELECT 1 FROM referrals WHERE contact_id=?", (r["id"],)).fetchone()
        if not exists:
            c.execute("INSERT INTO referrals (referrer_contact_id, name, context, status, contact_id, created_at, updated_at) "
                      "VALUES (?,?,?,?,?,?,?)", (r["referred_by_contact_id"], r["name"], r["role"], "promoted",
                                                 r["id"], r["created_at"], now()))
    # old follow-ups recorded promises; promises now live only in tasks
    c.execute("UPDATE followups SET status='replaced' WHERE kind='keep_promise' AND status='open'")
    _log_write(c, "migration", "migrate_data", {"columns": [m[1] for m in MIGRATIONS]})


def reset_db() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    init_db()


def _rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def _log_write(c, run_id, action, detail) -> None:
    c.execute("INSERT INTO memory_writes (run_id, action, detail, created_at) VALUES (?,?,?,?)",
              (run_id, action, json.dumps(detail, ensure_ascii=False), now()))


def _bump(c, contact_id: int | None) -> None:
    """Any change that the relationship summary depends on increments the contact's memory_version."""
    if contact_id:
        c.execute("UPDATE contacts SET memory_version=COALESCE(memory_version,0)+1 WHERE id=?", (contact_id,))


# =============== career questions ===============
def add_question(text: str) -> int:
    with connect() as c:
        return c.execute("INSERT INTO questions (text, created_at) VALUES (?,?)", (text.strip(), now())).lastrowid


def list_questions() -> list[dict]:
    with connect() as c:
        return _rows(c.execute("SELECT * FROM questions ORDER BY id"))


def delete_question(qid: int) -> None:
    with connect() as c:
        c.execute("DELETE FROM evidence WHERE question_id=?", (qid,))
        c.execute("DELETE FROM questions WHERE id=?", (qid,))


def question_status(qid: int) -> str:
    """Deterministic: unanswered | initial | mixed | converging (>=2 people agree, nobody disagrees)."""
    ev = list_evidence(question_id=qid)
    if not ev:
        return "unanswered"
    stances = {e["stance"] for e in ev}
    if "supports" in stances and "challenges" in stances:
        return "mixed"
    if len({e["contact_id"] for e in ev if e["stance"] == "supports"}) >= 2:
        return "converging"
    return "initial"


def add_evidence(question_id: int, encounter_id: int, contact_id: int, claim: str, stance: str, run_id=None) -> int:
    with connect() as c:
        vid = c.execute("INSERT INTO evidence (question_id, encounter_id, contact_id, claim, stance, created_at) "
                        "VALUES (?,?,?,?,?,?)", (question_id, encounter_id, contact_id, claim, stance, now())).lastrowid
        _log_write(c, run_id, "add_evidence", {"evidence_id": vid, "question_id": question_id, "stance": stance})
        return vid


def list_evidence(question_id=None, contact_id=None, encounter_id=None) -> list[dict]:
    q = ("SELECT v.*, c.name AS contact_name, e.date AS encounter_date, qq.text AS question FROM evidence v "
         "JOIN contacts c ON c.id=v.contact_id JOIN encounters e ON e.id=v.encounter_id "
         "JOIN questions qq ON qq.id=v.question_id WHERE 1=1")
    args = []
    for col, val in (("v.question_id", question_id), ("v.contact_id", contact_id), ("v.encounter_id", encounter_id)):
        if val is not None:
            q += f" AND {col}=?"
            args.append(val)
    with connect() as c:
        return _rows(c.execute(q + " ORDER BY v.id", args))


# =============== contacts ===============
def norm_tags(tags) -> str:
    if isinstance(tags, str):
        tags = tags.split(",")
    out = []
    for t in tags or []:
        t = str(t).strip()
        if t and t.lower() not in [x.lower() for x in out]:
            out.append(t)
    return ", ".join(out)


def tag_list(contact: dict) -> list[str]:
    return [t.strip() for t in (contact.get("tags") or "").split(",") if t.strip()]


def add_contact(name: str, role: str = "", org: str = "", referred_by: int | None = None, how_met: str = "",
                tags="", status: str = "contacted", run_id: str | None = "manual") -> int:
    with connect() as c:
        cid = c.execute(
            "INSERT INTO contacts (name, role, org, referred_by_contact_id, how_met, tags, status, status_updated_at, "
            "memory_version, created_at) VALUES (?,?,?,?,?,?,?,?,0,?)",
            (name.strip(), (role or "").strip(), (org or "").strip(), referred_by, (how_met or "").strip(),
             norm_tags(tags), status, now(), now())).lastrowid
        _log_write(c, run_id, "add_contact", {"contact_id": cid, "name": name, "referred_by": referred_by})
        return cid


def get_contact(cid: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM contacts WHERE id=?", (cid,)).fetchone()
        return dict(r) if r else None


def list_contacts() -> list[dict]:
    with connect() as c:
        return _rows(c.execute("SELECT * FROM contacts ORDER BY name"))


def find_contact_by_name(name: str) -> dict | None:
    """Exact full-name match first, then a unique first-name match."""
    name = (name or "").strip().lower()
    if not name:
        return None
    cs = list_contacts()
    exact = [c for c in cs if c["name"].lower() == name]
    if exact:
        return exact[0]
    first = [c for c in cs if c["name"].split()[0].lower() == name.split()[0]]
    return first[0] if len(first) == 1 else None


def update_profile(cid: int, role=None, org=None, tags=None, how_met=None, run_id="manual") -> None:
    with connect() as c:
        changed = {}
        for col, val in (("role", role), ("org", org), ("how_met", how_met)):
            if val is not None:
                c.execute(f"UPDATE contacts SET {col}=? WHERE id=?", (val.strip(), cid))
                changed[col] = val
        if tags is not None:
            c.execute("UPDATE contacts SET tags=? WHERE id=?", (norm_tags(tags), cid))
            changed["tags"] = norm_tags(tags)
        if changed:
            _bump(c, cid)
            _log_write(c, run_id, "update_profile", {"contact_id": cid, **changed})


def add_tags(cid: int, new_tags: list[str], run_id="manual") -> None:
    update_profile(cid, tags=tag_list(get_contact(cid)) + list(new_tags), run_id=run_id)


def set_contact_status(cid: int, status: str, run_id="manual") -> None:
    """Relationship status: contacted (reached out, no conversation yet) | connected (conversation logged)."""
    with connect() as c:
        c.execute("UPDATE contacts SET status=?, status_updated_at=? WHERE id=?", (status, now(), cid))
        _bump(c, cid)
        _log_write(c, run_id, "set_contact_status", {"contact_id": cid, "status": status})


def memory_version(cid: int) -> int:
    with connect() as c:
        r = c.execute("SELECT memory_version FROM contacts WHERE id=?", (cid,)).fetchone()
        return (r["memory_version"] or 0) if r else 0


# =============== encounters ===============
def add_encounter(contact_id: int, date: str, raw_text: str, run_id=None, extracted: dict | None = None) -> int:
    with connect() as c:
        eid = c.execute("INSERT INTO encounters (contact_id, date, raw_text, extracted_json, created_at) VALUES (?,?,?,?,?)",
                        (contact_id, date, raw_text, json.dumps(extracted, ensure_ascii=False) if extracted else None,
                         now())).lastrowid
        _bump(c, contact_id)
        _log_write(c, run_id, "add_encounter", {"encounter_id": eid, "contact_id": contact_id, "date": date})
        return eid


def get_encounter(eid: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT e.*, c.name AS contact_name FROM encounters e JOIN contacts c ON c.id=e.contact_id "
                      "WHERE e.id=?", (eid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["extracted"] = json.loads(d["extracted_json"]) if d.get("extracted_json") else None
    return d


def list_encounters(contact_id: int | None = None) -> list[dict]:
    with connect() as c:
        if contact_id is None:
            return _rows(c.execute("SELECT e.*, c.name AS contact_name FROM encounters e JOIN contacts c "
                                   "ON c.id=e.contact_id ORDER BY e.date, e.id"))
        return _rows(c.execute("SELECT * FROM encounters WHERE contact_id=? ORDER BY date, id", (contact_id,)))


def last_encounter_date(contact_id: int) -> str | None:
    es = list_encounters(contact_id)
    return es[-1]["date"] if es else None


def latest_encounter_id() -> int | None:
    with connect() as c:
        r = c.execute("SELECT id FROM encounters ORDER BY date DESC, id DESC LIMIT 1").fetchone()
        return r["id"] if r else None


# =============== facts: correct / add / update / remove ===============
def add_fact(contact_id: int, encounter_id: int | None, type_: str, text: str, run_id=None,
             source: str = "conversation") -> int:
    with connect() as c:
        fid = c.execute("INSERT INTO facts (contact_id, encounter_id, type, text, source, created_at) VALUES (?,?,?,?,?,?)",
                        (contact_id, encounter_id, type_, text, source, now())).lastrowid
        _bump(c, contact_id)
        _log_write(c, run_id, "add_fact", {"fact_id": fid, "contact_id": contact_id, "type": type_, "text": text,
                                           "source": source})
        return fid


def get_fact(fid: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM facts WHERE id=?", (fid,)).fetchone()
        return dict(r) if r else None


def list_facts(contact_id: int, statuses=("current",)) -> list[dict]:
    q = (f"SELECT f.*, e.date AS encounter_date FROM facts f LEFT JOIN encounters e ON e.id=f.encounter_id "
         f"WHERE f.contact_id=? AND f.status IN ({','.join('?' * len(statuses))}) ORDER BY f.id")
    with connect() as c:
        return _rows(c.execute(q, (contact_id, *statuses)))


def supersede_fact(fact_id: int, by_fact_id: int | None, run_id=None) -> None:
    with connect() as c:
        c.execute("UPDATE facts SET status='superseded', superseded_by=? WHERE id=?", (by_fact_id, fact_id))
        r = c.execute("SELECT contact_id FROM facts WHERE id=?", (fact_id,)).fetchone()
        _bump(c, r["contact_id"] if r else None)
        _log_write(c, run_id, "supersede_fact", {"fact_id": fact_id, "superseded_by": by_fact_id})


def correct_fact(fact_id: int, new_text: str, run_id="manual") -> None:
    """Correct: the stored text was wrong (bad extraction). Edit in place; the old text is kept in the audit log."""
    old = get_fact(fact_id)
    with connect() as c:
        c.execute("UPDATE facts SET text=?, edited_at=? WHERE id=?", (new_text.strip(), now(), fact_id))
        _bump(c, old["contact_id"])
        _log_write(c, run_id, "correct_fact", {"fact_id": fact_id, "before": old["text"], "after": new_text.strip()})
    mark_dependents_for_review(fact_id, f"Based on a detail you corrected (“{old['text']}”).")


def update_fact(fact_id: int, new_text: str, run_id="manual") -> int:
    """Update: something changed in the real world. New current fact; the old one stays as history."""
    old = get_fact(fact_id)
    new_id = add_fact(old["contact_id"], None, old["type"], new_text.strip(), run_id, source="user_added")
    supersede_fact(fact_id, new_id, run_id)
    mark_dependents_for_review(fact_id, f"Based on something that has changed (“{old['text']}”).")
    return new_id


def remove_fact(fact_id: int, run_id="manual") -> None:
    """Remove: should never have been stored. Soft delete; hidden from the UI and from the model."""
    old = get_fact(fact_id)
    with connect() as c:
        c.execute("UPDATE facts SET status='removed', edited_at=? WHERE id=?", (now(), fact_id))
        _bump(c, old["contact_id"])
        _log_write(c, run_id, "remove_fact", {"fact_id": fact_id, "text": old["text"]})
    mark_dependents_for_review(fact_id, f"Based on a detail you removed (“{old['text']}”).")


def mark_dependents_for_review(fact_id: int, note: str) -> None:
    """AI suggestions that cited this fact, and the Momentum snapshot of the conversation it came from,
    are flagged so they are no longer shown as reliable current advice."""
    f = get_fact(fact_id)
    with connect() as c:
        n = 0
        for r in c.execute("SELECT id, based_on_fact_ids FROM followups WHERE status IN ('open','saved')").fetchall():
            if fact_id in json.loads(r["based_on_fact_ids"] or "[]"):
                c.execute("UPDATE followups SET needs_review=1, review_note=? WHERE id=?", (note, r["id"]))
                n += 1
        if f and f["encounter_id"]:
            c.execute("UPDATE encounter_insights SET needs_review=1, review_note=? WHERE encounter_id=?",
                      (note, f["encounter_id"]))
        _log_write(c, "manual", "mark_dependents_for_review", {"fact_id": fact_id, "followups_flagged": n})


# =============== tasks: commitments and the person's suggestions ===============
def add_task(contact_id: int, encounter_id, owner: str, kind: str, text: str, run_id=None) -> int:
    with connect() as c:
        tid = c.execute("INSERT INTO tasks (contact_id, encounter_id, owner, kind, text, created_at) VALUES (?,?,?,?,?,?)",
                        (contact_id, encounter_id, owner, kind, text, now())).lastrowid
        _bump(c, contact_id)
        _log_write(c, run_id, "add_task", {"task_id": tid, "owner": owner, "kind": kind, "text": text})
        return tid


def set_task_status(task_id: int, status: str, run_id="manual") -> None:
    """open | done | dismissed. A pure state change — never calls the model."""
    with connect() as c:
        c.execute("UPDATE tasks SET status=?, completed_at=? WHERE id=?",
                  (status, now() if status == "done" else None, task_id))
        r = c.execute("SELECT contact_id FROM tasks WHERE id=?", (task_id,)).fetchone()
        _bump(c, r["contact_id"] if r else None)
        _log_write(c, run_id, "set_task_status", {"task_id": task_id, "status": status})


def edit_task(task_id: int, text: str, owner: str | None = None, run_id="manual") -> None:
    with connect() as c:
        old = dict(c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())
        c.execute("UPDATE tasks SET text=?, owner=COALESCE(?, owner), edited_at=? WHERE id=?", (text, owner, now(), task_id))
        _bump(c, old["contact_id"])
        _log_write(c, run_id, "edit_task", {"task_id": task_id, "before": old["text"], "after": text})


def get_task(task_id: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(r) if r else None


def list_tasks(contact_id=None, status=None, encounter_id=None, kind=None) -> list[dict]:
    q = "SELECT t.*, c.name AS contact_name FROM tasks t JOIN contacts c ON c.id=t.contact_id WHERE 1=1"
    args = []
    for col, val in (("t.contact_id", contact_id), ("t.status", status), ("t.encounter_id", encounter_id), ("t.kind", kind)):
        if val is not None:
            q += f" AND {col}=?"
            args.append(val)
    with connect() as c:
        return _rows(c.execute(q + " ORDER BY t.id", args))


# =============== resources ===============
def add_resource(encounter_id, recommended_by: int, title: str, note: str = "", run_id=None) -> int:
    with connect() as c:
        rid = c.execute("INSERT INTO resources (encounter_id, recommended_by, title, note, created_at) VALUES (?,?,?,?,?)",
                        (encounter_id, recommended_by, title, note, now())).lastrowid
        _log_write(c, run_id, "add_resource", {"resource_id": rid, "title": title})
        return rid


def list_resources(contact_id=None, encounter_id=None) -> list[dict]:
    q = ("SELECT r.*, e.date AS encounter_date, c.name AS contact_name FROM resources r "
         "LEFT JOIN encounters e ON e.id=r.encounter_id LEFT JOIN contacts c ON c.id=r.recommended_by WHERE 1=1")
    args = []
    if contact_id is not None:
        q += " AND r.recommended_by=?"
        args.append(contact_id)
    if encounter_id is not None:
        q += " AND r.encounter_id=?"
        args.append(encounter_id)
    with connect() as c:
        return _rows(c.execute(q + " ORDER BY r.id", args))


# =============== referrals (separate from contacts) ===============
def add_referral(referrer_id: int, encounter_id, name: str, context: str = "", run_id=None) -> int:
    with connect() as c:
        rid = c.execute("INSERT INTO referrals (referrer_contact_id, encounter_id, name, context, created_at, updated_at) "
                        "VALUES (?,?,?,?,?,?)", (referrer_id, encounter_id, name.strip(), context, now(), now())).lastrowid
        _bump(c, referrer_id)
        _log_write(c, run_id, "add_referral", {"referral_id": rid, "referrer": referrer_id, "name": name})
        return rid


def get_referral(rid: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT f.*, c.name AS referrer_name FROM referrals f JOIN contacts c ON c.id=f.referrer_contact_id "
                      "WHERE f.id=?", (rid,)).fetchone()
        return dict(r) if r else None


def list_referrals(referrer_id=None, encounter_id=None, status=None) -> list[dict]:
    q = ("SELECT f.*, r.name AS referrer_name, e.date AS encounter_date, k.status AS contact_status "
         "FROM referrals f JOIN contacts r ON r.id=f.referrer_contact_id LEFT JOIN encounters e ON e.id=f.encounter_id "
         "LEFT JOIN contacts k ON k.id=f.contact_id WHERE 1=1")
    args = []
    for col, val in (("f.referrer_contact_id", referrer_id), ("f.encounter_id", encounter_id), ("f.status", status)):
        if val is not None:
            q += f" AND {col}=?"
            args.append(val)
    with connect() as c:
        return _rows(c.execute(q + " ORDER BY f.id", args))


def referral_for_contact(contact_id: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT f.*, r.name AS referrer_name FROM referrals f JOIN contacts r ON r.id=f.referrer_contact_id "
                      "WHERE f.contact_id=? ORDER BY f.id LIMIT 1", (contact_id,)).fetchone()
        return dict(r) if r else None


def open_referrals_matching(name: str) -> list[dict]:
    first = (name or "").strip().lower().split()[:1]
    if not first:
        return []
    return [r for r in list_referrals(status="suggested") if r["name"].lower().split()[0] == first[0]]


def promote_referral(rid: int, run_id="manual") -> int:
    """Turn a recommendation into a contact without losing its origin."""
    r = get_referral(rid)
    cid = add_contact(r["name"], role=r["context"] or "", referred_by=r["referrer_contact_id"],
                      how_met=f"Introduced by {r['referrer_name']}", status="contacted", run_id=run_id)
    link_referral(rid, cid, run_id)
    return cid


def link_referral(rid: int, contact_id: int, run_id="manual") -> None:
    r = get_referral(rid)
    with connect() as c:
        c.execute("UPDATE referrals SET status='promoted', contact_id=?, updated_at=? WHERE id=?", (contact_id, now(), rid))
        c.execute("UPDATE contacts SET referred_by_contact_id=? WHERE id=?", (r["referrer_contact_id"], contact_id))
        _bump(c, r["referrer_contact_id"])
        _log_write(c, run_id, "link_referral", {"referral_id": rid, "contact_id": contact_id})


def set_referral_status(rid: int, status: str, run_id="manual") -> None:
    r = get_referral(rid)
    with connect() as c:
        c.execute("UPDATE referrals SET status=?, updated_at=? WHERE id=?", (status, now(), rid))
        _bump(c, r["referrer_contact_id"])
        _log_write(c, run_id, "set_referral_status", {"referral_id": rid, "status": status})


# =============== AI suggestions (follow-ups) ===============
def add_followup(contact_id: int, kind: str, title: str, why: str = "", due_date=None, timing_label: str = "",
                 draft=None, source_contact_id=None, encounter_id=None, run_id=None, based_on_fact_ids=None) -> int:
    with connect() as c:
        fid = c.execute(
            "INSERT INTO followups (contact_id, source_contact_id, encounter_id, run_id, kind, title, why, due_date, "
            "timing_label, draft, based_on_fact_ids, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (contact_id, source_contact_id, encounter_id, run_id, kind, title, why, due_date, timing_label, draft,
             json.dumps(based_on_fact_ids or []), now())).lastrowid
        _log_write(c, run_id, "add_followup", {"followup_id": fid, "kind": kind, "title": title})
        return fid


def list_followups(contact_id=None, statuses=("open", "saved"), encounter_id=None, run_id=None,
                   source_contact_id=None) -> list[dict]:
    q = (f"SELECT f.*, c.name AS contact_name FROM followups f JOIN contacts c ON c.id=f.contact_id "
         f"WHERE f.status IN ({','.join('?' * len(statuses))})")
    args = list(statuses)
    for col, val in (("f.contact_id", contact_id), ("f.encounter_id", encounter_id), ("f.run_id", run_id),
                     ("f.source_contact_id", source_contact_id)):
        if val is not None:
            q += f" AND {col}=?"
            args.append(val)
    with connect() as c:
        return _rows(c.execute(q + " ORDER BY f.needs_review, f.id", args))


def set_followup_status(fid: int, status: str) -> None:
    """open | saved | done | dismissed. Suggestions never turn into obligations on their own."""
    with connect() as c:
        c.execute("UPDATE followups SET status=?, done_at=?, needs_review=CASE WHEN ?='dismissed' THEN 0 ELSE needs_review END "
                  "WHERE id=?", (status, now() if status == "done" else None, status, fid))
        _log_write(c, "manual", "set_followup_status", {"followup_id": fid, "status": status})


def retire_suggestion_ids(source_contact_id: int, ids, run_id=None) -> int:
    """E2: retire only the open suggestions the model said are outdated. Ids must belong to this relationship."""
    ids = [int(i) for i in ids]
    with connect() as c:
        n = 0
        for i in ids:
            n += c.execute("UPDATE followups SET status='replaced' WHERE id=? AND source_contact_id=? AND status='open'",
                           (i, source_contact_id)).rowcount
        _log_write(c, run_id, "retire_suggestions", {"source_contact_id": source_contact_id, "ids": ids, "count": n})
        return n


def log_check(run_id, action: str, detail: dict) -> None:
    """Record a deterministic harness check in the run's write log so it shows up in Behind the scenes."""
    with connect() as c:
        _log_write(c, run_id, action, detail)


def retire_suggestions(source_contact_id: int, run_id=None) -> int:
    """Before new suggestions are saved for a relationship, retire the previous *unsaved* open ones.
    Saved, done and dismissed suggestions stay."""
    with connect() as c:
        n = c.execute("UPDATE followups SET status='replaced' WHERE source_contact_id=? AND status='open'",
                      (source_contact_id,)).rowcount
        _log_write(c, run_id, "retire_suggestions", {"source_contact_id": source_contact_id, "count": n})
        return n


# =============== AI caches ===============
def save_insights(encounter_id: int, contact_id: int, run_id: str, understanding: str, ideas, gaps,
                  ways_to_continue, question_updates, no_action_needed: bool) -> None:
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO encounter_insights (encounter_id, contact_id, run_id, understanding, ideas, gaps, "
                  "ways_to_continue, question_updates, no_action_needed, needs_review, created_at) "
                  "VALUES (?,?,?,?,?,?,?,?,?,0,?)",
                  (encounter_id, contact_id, run_id, understanding, json.dumps(ideas, ensure_ascii=False),
                   json.dumps(gaps, ensure_ascii=False), json.dumps(ways_to_continue, ensure_ascii=False),
                   json.dumps(question_updates, ensure_ascii=False), int(no_action_needed), now()))
        _log_write(c, run_id, "save_insights", {"encounter_id": encounter_id})


def get_insights(encounter_id: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM encounter_insights WHERE encounter_id=?", (encounter_id,)).fetchone()
    if not r:
        return None
    d = dict(r)
    for k in ("ideas", "gaps", "ways_to_continue", "question_updates"):
        d[k] = json.loads(d[k] or "[]")
    return d


def latest_insights(contact_id: int) -> dict | None:
    es = list_encounters(contact_id)
    for e in reversed(es):
        ins = get_insights(e["id"])
        if ins:
            return ins
    return None


def save_connection_state(cid: int, summary: str, keep_in_mind: list, run_id: str, based_on_version: int) -> None:
    with connect() as c:
        c.execute("INSERT OR REPLACE INTO connection_state (contact_id, summary, keep_in_mind, based_on_version, run_id, "
                  "updated_at) VALUES (?,?,?,?,?,?)",
                  (cid, summary, json.dumps(keep_in_mind, ensure_ascii=False), based_on_version, run_id, now()))
        _log_write(c, run_id, "save_connection_state", {"contact_id": cid, "based_on_version": based_on_version})


def get_connection_state(cid: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM connection_state WHERE contact_id=?", (cid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["keep_in_mind"] = json.loads(d["keep_in_mind"] or "[]")
    d["stale"] = (d["based_on_version"] or 0) != memory_version(cid)
    return d


# =============== runs (trace) ===============
def log_run(**kw) -> None:
    cols = ["run_id", "step", "prompt_version", "model", "input_context", "prompt", "raw_output", "parsed_output",
            "validation_errors", "latency_ms"]
    with connect() as c:
        c.execute(f"INSERT INTO runs ({','.join(cols)}, created_at) VALUES ({','.join('?' * len(cols))}, ?)",
                  (*[kw.get(k) for k in cols], now()))


def list_runs(limit: int = 300) -> list[dict]:
    with connect() as c:
        return _rows(c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)))


def list_memory_writes(run_id: str) -> list[dict]:
    with connect() as c:
        return _rows(c.execute("SELECT * FROM memory_writes WHERE run_id=? ORDER BY id", (run_id,)))


# =============== context builders (what the model gets to see) ===============
def contact_memory(cid: int) -> dict:
    """Everything Orbit knows about one person, with ids so the model can cite them.
    Removed facts are excluded; superseded facts are given as history."""
    contact = get_contact(cid)
    ref = referral_for_contact(cid)
    return {
        "contact": {"id": cid, "name": contact["name"], "role": contact["role"], "org": contact["org"],
                    "career_tags": tag_list(contact), "how_met": contact.get("how_met"),
                    "relationship_status": contact.get("status"),
                    "introduced_by": ref["referrer_name"] if ref else None,
                    "introduction_context": ref["context"] if ref else None},
        "encounters": [{"id": e["id"], "date": e["date"], "notes": e["raw_text"]} for e in list_encounters(cid)],
        "current_facts": [{"id": f["id"], "type": f["type"], "text": f["text"], "from_date": f["encounter_date"],
                           "source": f.get("source") or "conversation", "edited_by_student": bool(f.get("edited_at"))}
                          for f in list_facts(cid)],
        "no_longer_true": [{"text": f["text"], "from_date": f["encounter_date"]}
                           for f in list_facts(cid, ("superseded",))],
        "open_tasks": [{"id": t["id"], "owner": t["owner"], "kind": t["kind"], "text": t["text"]}
                       for t in list_tasks(cid, "open")],
        "finished_tasks": [{"owner": t["owner"], "text": t["text"], "status": t["status"]}
                           for t in list_tasks(cid) if t["status"] != "open"],
        "resources": [{"title": r["title"], "note": r["note"]} for r in list_resources(cid)],
        "people_they_recommended": [{"name": r["name"], "context": r["context"], "status": r["status"]}
                                    for r in list_referrals(referrer_id=cid)],
        "open_suggestions": [{"id": f["id"], "kind": f["kind"], "with_person": f["contact_name"], "title": f["title"]}
                             for f in list_followups(statuses=("open",), source_contact_id=cid)],
        "saved_suggestions": [{"title": f["title"]} for f in list_followups(cid, ("saved",))],
        "done_or_dismissed_suggestions": [{"title": f["title"], "status": f["status"]}
                                          for f in list_followups(cid, ("done", "dismissed"))],
    }


def other_contacts_summary(exclude_id: int | None = None) -> list[dict]:
    out = []
    for c in list_contacts():
        if c["id"] == exclude_id:
            continue
        out.append({"name": c["name"], "role": c["role"], "org": c["org"], "career_tags": tag_list(c),
                    "relationship_status": c.get("status"),
                    "current_facts": [{"type": f["type"], "text": f["text"]} for f in list_facts(c["id"])]})
    return out


def delete_contact_if_empty(cid: int) -> bool:
    """Undo a contact created at the start of logging if the user discards before saving anything."""
    with connect() as c:
        for t in ("encounters", "facts", "tasks"):
            if c.execute(f"SELECT 1 FROM {t} WHERE contact_id=? LIMIT 1", (cid,)).fetchone():
                return False
        c.execute("UPDATE referrals SET status='suggested', contact_id=NULL WHERE contact_id=?", (cid,))
        c.execute("DELETE FROM referrals WHERE referrer_contact_id=? AND encounter_id IS NULL", (cid,))
        c.execute("DELETE FROM followups WHERE contact_id=?", (cid,))
        c.execute("DELETE FROM connection_state WHERE contact_id=?", (cid,))
        c.execute("DELETE FROM contacts WHERE id=?", (cid,))
        _log_write(c, "manual", "delete_empty_contact", {"contact_id": cid})
        return True


def update_question(qid: int, text: str) -> None:
    with connect() as c:
        c.execute("UPDATE questions SET text=? WHERE id=?", (text.strip(), qid))

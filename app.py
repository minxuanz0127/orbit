"""Orbit — remember what mattered, explore what's next, grow the relationship.  Run:  streamlit run app.py

Three pages:
  Log        — record a conversation (or just add a person), review what Orbit understood, save
  Momentum   — what one saved conversation means and how to continue (dated AI snapshot + live statuses)
  My Network — every person's evolving relationship record: Where Things Stand / Explore / History
Developer mode adds "Behind the scenes" (model traces) for evaluation.
"""
import json
import uuid
from datetime import date

import pandas as pd
import streamlit as st

from core import db, llm, pipeline
from core.schemas import Extraction
from core.seed import load_demo

st.set_page_config(page_title="Orbit", page_icon="🪐", layout="centered", initial_sidebar_state="collapsed")
backup = db.init_db()

LOG, MOMENTUM, NETWORK, TRACE = "Log", "Momentum", "My Network", "Behind the scenes"
NAV = [(LOG, "Log", "Record a conversation"),
       (MOMENTUM, "Momentum", "What it means, what's next"),
       (NETWORK, "My Network", "Every relationship over time")]
FACT_TYPES = {"career": "Career", "interest": "Interest / current work", "preference": "Preference",
              "boundary": "Boundary / availability", "personal": "Personal", "user_assumption": "My guess (unsure)",
              "other": "Other"}
FACT_LABEL_TO_TYPE = {v: k for k, v in FACT_TYPES.items()}
STANCE_ICON = {"supports": ":green[Agrees]", "challenges": ":orange[Disagrees]", "nuance": ":gray[Adds nuance]"}
AI_NOTE = "Orbit's idea, based only on your conversations"
INPUT, GUIDE = "Input my notes", "Guide me with questions"
NOTES_PLACEHOLDER = """Messy is fine — a few words per line is enough. For example:

Who: Alex Chen, AI governance researcher at a think tank
Talked about: how he moved from econ into AI policy
Advice that stuck: econ training is valued; learn how AI models are evaluated
Recommended: an online course on AI evaluation; talk to Daniel Okafor
Promises: I'll send him my paper / he'll intro me to Daniel
Worth remembering: busy until mid-January, prefers short emails"""

# ============================================================================
# STYLE — Ultra-minimal editorial look. CSS only: no logic depends on anything here.
# ============================================================================
STYLE = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* ---- canvas & type ---- */
html, body, .stApp, .stMarkdown, p, li, label, input, textarea, button, h1, h2, h3, h4, h5, h6 {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
.stApp { background: #FAFAFA; }
[data-testid="stMainBlockContainer"], .block-container { max-width: 820px; padding-top: 2.5rem; }
h1, h2, h3, h4 { color: #111827; letter-spacing: -0.025em; }
h2 { font-size: 2.4rem !important; font-weight: 750 !important; }
h3 { font-size: 1.65rem !important; font-weight: 700 !important; }
h4 { font-size: 1.15rem !important; font-weight: 650 !important; }
.stMarkdown p, .stMarkdown li { font-size: 0.95rem; line-height: 1.6; color: #1F2937; }
[data-testid="stCaptionContainer"], .stCaption { color: #6B7280; }
hr { border-color: #EAEAEA !important; }

/* ---- hairline instead of boxes ---- */
[data-testid="stVerticalBlockBorderWrapper"] { border: 1px solid #EAEAEA !important; border-radius: 12px; box-shadow: none; background: #FFFFFF; }
[data-testid="stExpander"] details { border: none; border-bottom: 1px solid #EAEAEA; border-radius: 0; }

/* ---- inputs: soft fill, no harsh outline, gray placeholders ---- */
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {
  background: #F4F4F5 !important; border-color: transparent !important; border-radius: 8px !important;
}
[data-baseweb="textarea"] { border-radius: 12px !important; }
textarea { line-height: 1.6 !important; }
input::placeholder, textarea::placeholder { color: #9CA3AF !important; opacity: 1 !important; }
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within { border-color: #D1D5DB !important; }

/* ---- buttons: obsidian pill for the main action, quiet ghosts for the rest ---- */
[data-testid="stBaseButton-primary"] {
  background: #111827 !important; color: #FFFFFF !important; border: none !important;
  border-radius: 9999px !important; padding: 8px 24px !important; width: auto !important;
}
[data-testid="stBaseButton-primary"]:hover { background: #1F2937 !important; }
[data-testid="stBaseButton-secondary"], [data-testid="stPopover"] button {
  border: 1px solid #EAEAEA !important; background: transparent !important; box-shadow: none !important; border-radius: 8px !important;
}

/* small action buttons (Done, Dismiss, Save, Open...): light outlined pills, never cut off */
[data-testid="stBaseButton-tertiary"] {
  border: 1px solid #E5E7EB !important; background: #FFFFFF !important; border-radius: 9999px !important;
  padding: 3px 14px !important; min-height: 0 !important; color: #374151 !important; width: auto !important;
}
[data-testid="stBaseButton-tertiary"]:hover { background: #F4F4F5 !important; border-color: #D1D5DB !important; color: #111827 !important; }
[data-testid="stBaseButton-tertiary"] p { font-size: 0.82rem !important; font-weight: 500; white-space: nowrap !important;
  overflow: visible !important; text-overflow: clip !important; }
[data-testid="stCheckbox"] label p { white-space: normal !important; }

/* ---- header ---- */
.orbit-label { font-size: 11px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: #6B7280; margin: 0.35rem 0; }
.st-key-settings button, .st-key-addtopic button, .st-key-topics [data-testid="stPopover"] button {
  border: none !important; background: transparent !important; color: #6B7280 !important; padding: 0 !important; min-height: 0 !important;
}
.st-key-settings, .st-key-addtopic { display: flex; justify-content: flex-end; }
.st-key-topics [data-testid="stColumn"]:not(:last-child), .st-key-topics [data-testid="column"]:not(:last-child) { border-right: 1px solid #EAEAEA; padding-right: 1rem; }
.orbit-topic { font-size: 0.95rem; font-weight: 600; color: #111827; line-height: 1.4; margin-bottom: 0.3rem; }
.orbit-status { font-size: 0.82rem; color: #6B7280; }
.orbit-dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }

/* ---- underline tabs ---- */
.st-key-navbar { border-bottom: 1px solid #EAEAEA; margin-top: 0.5rem; }
.st-key-navbar button {
  background: transparent !important; border: none !important; border-radius: 0 !important; width: 100% !important;
  border-bottom: 2px solid transparent !important; padding: 10px 4px 14px !important; min-height: 0 !important; color: #6B7280 !important;
}
.st-key-navbar button p { font-size: 1.05rem; font-weight: 500; letter-spacing: -0.01em; color: #9CA3AF; }
/* tabs never fill on hover / focus / press — only the text and underline change */
.st-key-navbar button:hover, .st-key-navbar button:focus, .st-key-navbar button:active,
.st-key-navbar [data-testid="stBaseButton-primary"]:hover, .st-key-navbar [data-testid="stBaseButton-primary"]:focus,
.st-key-navbar [data-testid="stBaseButton-primary"]:active {
  background: transparent !important; box-shadow: none !important; outline: none !important;
}
.st-key-navbar [data-testid="stBaseButton-secondary"]:hover { border-bottom: 2px solid #E5E7EB !important; }
.st-key-navbar [data-testid="stBaseButton-secondary"]:hover p { color: #4B5563; }
/* arrows sit centred in the gap between tabs, aligned with the text */
.st-key-nav_Log, .st-key-nav_Momentum { position: relative; overflow: visible; }
.st-key-nav_Log::after, .st-key-nav_Momentum::after {
  content: "→"; position: absolute; right: -1rem; top: 50%; transform: translate(50%, -60%);
  color: #C4C8CF; font-size: 1.2rem; pointer-events: none;
}
.st-key-navbar [data-testid="stBaseButton-primary"] { border-bottom: 3px solid #2563EB !important; }
.st-key-navbar [data-testid="stBaseButton-primary"] p { font-size: 1.35rem; font-weight: 700; color: #111827; letter-spacing: -0.02em; }


/* ---- Momentum: understand -> do | explore ---- */
.orbit-col-title { font-size: 1.4rem; font-weight: 700; color: #111827; letter-spacing: -0.02em; margin: 0.6rem 0 0; padding-top: 0.6rem; border-top: 3px solid #2563EB; }
.orbit-col-title.explore { border-top-color: #10B981; }
.orbit-sub.ai { color: #6D28D9; }
.orbit-kind.ai { color: #6D28D9; }
.orbit-col-sub { font-size: 0.82rem; color: #6B7280; margin: 0 0 0.6rem; padding-bottom: 0.6rem; border-bottom: 1px solid #EAEAEA; }
.orbit-sub { font-size: 0.78rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: #111827; margin: 1rem 0 0.3rem; }
.orbit-sub span { color: #9CA3AF; font-weight: 500; letter-spacing: 0; text-transform: none; }

/* ---- the three kinds of action ---- */
.orbit-kind { font-size: 1.1rem; font-weight: 650; color: #111827; letter-spacing: -0.015em; margin: 1.4rem 0 0.1rem; }
.orbit-kind-sub { font-size: 0.85rem; color: #6B7280; margin: 0 0 0.5rem; }
</style>"""
st.markdown(STYLE, unsafe_allow_html=True)

STATUS_DOT = {"unanswered": ("#D1D5DB", "No answers yet"), "initial": ("#3B82F6", "1 view so far"),
              "mixed": ("#F59E0B", "Mixed views"), "converging": ("#10B981", "People agree")}


def keyed(key: str):
    """st.container with a CSS hook; falls back to a plain container on older Streamlit."""
    try:
        return st.container(key=key)
    except TypeError:
        return st.container()


def label(text: str):
    st.markdown(f"<div class='orbit-label'>{text}</div>", unsafe_allow_html=True)


def sub_label(title: str, hint: str = "", ai: bool = False):
    st.markdown(f"<div class='orbit-sub{' ai' if ai else ''}'>{title}" + (f" <span>· {hint}</span>" if hint else "") + "</div>",
                unsafe_allow_html=True)


def kind_heading(title: str, sub: str, ai: bool = False):
    """The three kinds of action are always shown with the same large heading + one-line meaning."""
    st.markdown(f"<div class='orbit-kind{' ai' if ai else ''}'>{title}</div><div class='orbit-kind-sub'>{sub}</div>", unsafe_allow_html=True)


def wide_button(container, text, **kw):
    try:
        return container.button(text, width="stretch", **kw)
    except TypeError:   # older Streamlit
        return container.button(text, use_container_width=True, **kw)


# ---------------- navigation ----------------
def goto(page: str, **state):
    """Safe to call from callbacks or before st.rerun()."""
    st.session_state["page"] = page
    st.session_state.update(state)


st.session_state.setdefault("page", LOG)
if st.session_state["page"] == TRACE and not st.session_state.get("dev"):
    st.session_state["page"] = LOG


def update_question_cb(qid, key):
    text = st.session_state.get(key, "").strip()
    if text:
        db.update_question(qid, text)


def header():
    """Top of every page: name, settings, what you're exploring, and the three steps."""
    a, b = st.columns([5, 1], vertical_alignment="center")
    a.markdown("## Orbit")
    with b:
        with keyed("settings"):
            with st.popover("Settings"):
                st.toggle("Developer mode", key="dev", help="Shows model traces for evaluation")
                if st.session_state.get("dev"):
                    st.button("Open Behind the scenes", on_click=goto, args=(TRACE,))
                if llm.mock_mode():
                    st.warning("Mock mode: no API key found.")
                else:
                    st.caption(f"Model: `{llm.model_name()}`")
                if st.button("Reset demo data"):
                    load_demo()
                    st.session_state.clear()
                    st.rerun()
                if st.button("Start empty"):
                    db.reset_db()
                    st.session_state.clear()
                    st.rerun()
                if backup:
                    st.caption(f"Database upgraded. Backup: `{backup.split('/')[-1]}`")

    l, r = st.columns([5, 1], vertical_alignment="center")
    with l:
        label("What you're exploring")
    with r:
        with keyed("addtopic"):
            with st.popover("+ Add topic"):
                st.text_input("Topic", key="new_q", placeholder="Entry-level AI policy roles")

                def _add():
                    t = st.session_state.get("new_q", "").strip()
                    if t:
                        db.add_question(t)
                        st.session_state["new_q"] = ""
                st.button("Add", on_click=_add)

    qs = db.list_questions()
    if qs:
        with keyed("topics"):
            cols = st.columns(min(4, len(qs)))
            for i, q in enumerate(qs):
                ev = db.list_evidence(question_id=q["id"])
                people = len({e["contact_id"] for e in ev})
                color, text = STATUS_DOT[db.question_status(q["id"])]
                extra = f" · {people} {'person' if people == 1 else 'people'}" if people else ""
                with cols[i % len(cols)]:
                    st.markdown(f"<div class='orbit-topic'>{q['text']}</div>"
                                f"<div class='orbit-status'><span class='orbit-dot' style='background:{color}'></span>"
                                f"{text}{extra}</div>", unsafe_allow_html=True)
                    with st.popover("Details"):
                        for e in ev:
                            st.markdown(f"{STANCE_ICON[e['stance']]} **{e['contact_name']}** — {e['claim']}")
                        if not ev:
                            st.caption("No one has spoken to this yet.")
                        st.text_input("Edit topic", q["text"], key=f"qe{q['id']}")
                        c1, c2 = st.columns(2)
                        c1.button("Save", key=f"qs{q['id']}", on_click=update_question_cb, args=(q["id"], f"qe{q['id']}"))
                        c2.button("Remove", key=f"qr{q['id']}", on_click=db.delete_question, args=(q["id"],))
    else:
        st.caption("Add 1–3 short topics you want to figure out. Orbit links every conversation to them.")

    with keyed("navbar"):
        cols = st.columns(3, gap="medium")
        for col, (page, title, _sub) in zip(cols, NAV):
            col.button(title, key=f"nav_{page.replace(' ', '_')}",
                       type="primary" if st.session_state["page"] == page else "secondary",
                       on_click=goto, args=(page,))
    st.write("")


header()


# ---------------- shared renderers ----------------
def trace_link(run_id, key):
    if st.session_state.get("dev") and run_id:
        st.button("How did Orbit get this?", key=key, type="tertiary",
                  on_click=goto, args=(TRACE,), kwargs={"trace_run": run_id})


def show_error(err, run_id, key):
    st.error("Orbit couldn't finish this step. Your saved records are safe — try again in a moment.")
    st.caption(f"`{err}`")
    trace_link(run_id, key)


def person_name(cid):
    c = db.get_contact(cid)
    return c["name"] if c else "?"


def render_task(t: dict, key: str, contact_first: str):
    if t["kind"] == "commitment":
        who = "You" if t["owner"] == "me" else contact_first
        text = f"{who}: {t['text']}"
    else:
        text = t["text"]
    a, b = st.columns([3.2, 1.2], vertical_alignment="center")
    if t["status"] == "dismissed":
        a.markdown(f"~~{text}~~ · _dismissed_")
        b.button("Restore", key=f"rs{key}", on_click=db.set_task_status, args=(t["id"], "open"), type="tertiary")
        return
    done = a.checkbox(text, value=t["status"] == "done", key=f"tk{key}")
    if done != (t["status"] == "done"):
        db.set_task_status(t["id"], "done" if done else "open")
        st.rerun()
    if t["status"] == "open":
        b.button("Dismiss", key=f"ds{key}", on_click=db.set_task_status, args=(t["id"], "dismissed"), type="tertiary")


def render_suggestion(f: dict, key: str, show_person: bool = False):
    status = f["status"]
    with st.container(border=True):
        who = f" · with {f['contact_name']}" if show_person else ""
        tag = ":violet[Give back] · " if f["kind"] == "give_back" else ""
        title = f"{tag}**{f['title']}**{who}"
        if status in ("done", "dismissed", "replaced"):
            status_text = {"done": "Done", "dismissed": "Dismissed", "replaced": "Replaced by newer suggestions"}[status]
            st.markdown(f"~~{f['title']}~~{who} · _{status_text}_")
            return
        st.markdown(title)
        meta = " · ".join(x for x in [f.get("timing_label"), f.get("due_date") and f"around {f['due_date']}"] if x)
        if meta:
            st.caption(meta)
        if f.get("why"):
            st.markdown(f"<span style='font-size:0.9em'>{f['why']}</span>", unsafe_allow_html=True)
        if f.get("needs_review"):
            st.warning(f"Needs review: {f.get('review_note') or 'it relied on information that changed.'}")
        if f.get("draft"):
            with st.expander("Draft message"):
                st.code(f["draft"], language=None, wrap_lines=True)
                st.caption("Copy and edit it yourself. Orbit never sends messages.")
        # Keep / Dismiss answer "do I want this idea?" — one choice, side by side. Done is separate: "I did it".
        cols = st.columns([1, 1.15, 0.9, 1], vertical_alignment="center")
        if status == "open":
            cols[0].button("Keep", key=f"sv{key}", on_click=db.set_followup_status, args=(f["id"], "saved"),
                           type="tertiary", help="Keep this idea even when Orbit refreshes its suggestions")
        else:
            cols[0].markdown("<span style='font-size:0.82rem;color:#2563EB;font-weight:600'>Kept</span>",
                             unsafe_allow_html=True)
        cols[1].button("Dismiss", key=f"dm{key}", on_click=db.set_followup_status, args=(f["id"], "dismissed"),
                       type="tertiary", help="Not useful. Orbit won't suggest it again without new context")
        cols[3].button("Done", key=f"dn{key}", on_click=db.set_followup_status, args=(f["id"], "done"),
                       type="tertiary", help="You did it")


REF_STAGE = {"suggested": "Recommended", "not_pursuing": "Not pursuing"}


def referral_stage(r: dict) -> str:
    if r["status"] == "promoted":
        return "Connected" if r.get("contact_status") == "connected" else "Contacted"
    return REF_STAGE[r["status"]]


def render_referral(r: dict, key: str, show_referrer: bool = True):
    with st.container(border=True):
        src = f" · recommended by **{r['referrer_name']}**" + (f" on {r['encounter_date']}" if r.get("encounter_date") else "") if show_referrer else ""
        st.markdown(f"**{r['name']}**{src}")
        if r.get("context"):
            st.caption(r["context"])
        st.markdown(f"Recommended → Contacted → Connected · now: **{referral_stage(r)}**")
        cols = st.columns([1.7, 1.4, 0.9])
        if r["status"] == "suggested":
            if cols[0].button("Add to my network", key=f"pr{key}"):
                cid = db.promote_referral(r["id"])
                goto(NETWORK, open_contact=cid)
                st.rerun()
            cols[1].button("Not pursuing", key=f"np{key}", type="tertiary",
                           on_click=db.set_referral_status, args=(r["id"], "not_pursuing"))
        elif r["status"] == "not_pursuing":
            cols[0].button("Reconsider", key=f"rc{key}", type="tertiary",
                           on_click=db.set_referral_status, args=(r["id"], "suggested"))
        else:
            cols[0].button(f"Open {r['name'].split()[0]}", key=f"op{key}", type="tertiary",
                           on_click=goto, args=(NETWORK,), kwargs={"open_contact": r["contact_id"]})


# ================= LOG =================
def reset_log():
    st.session_state["log"] = {"step": "start"}
    for k in ("notes_box",):
        st.session_state.pop(k, None)


def page_log():
    log = st.session_state.setdefault("log", {"step": "start"})
    log.setdefault("nonce", uuid.uuid4().hex[:6])
    k = log["nonce"]
    step = log["step"]

    if step == "start":
        log_start(log, k)
        return

    contact = db.get_contact(log["contact_id"])
    st.subheader(f"Conversation with {contact['name']}")

    if step == "ask":
        st.caption("Answer in a few words. Leave anything blank to skip.")
        answers = [st.text_area(f"{i + 1}. {q}", key=f"ans{k}{i}", height=70) for i, q in enumerate(log["questions"])]
        a, b = st.columns([1, 4])
        if a.button("Continue", type="primary"):
            raw = pipeline.qa_to_text(log["questions"], answers)
            if not raw:
                st.warning("Answer at least one question.")
                return
            with st.spinner("Organizing your answers..."):
                ex, rid, err = pipeline.extract(contact["id"], log["date"], raw)
            if err:
                show_error(err, rid, "e_ask")
                return
            log.update(step="review", raw=raw, ex=ex.model_dump(), run_id=rid)
            st.rerun()
        b.button("Discard", on_click=discard_log, key="disc_ask")
        return

    if step == "more":
        st.markdown("**A few things your notes didn't mention**")
        st.caption("Optional. Answer what you remember and skip the rest.")
        answers = [st.text_input(q, key=f"more{k}{i}") for i, q in enumerate(log["extra"])]
        a, b = st.columns([1, 1])
        if a.button("Continue", type="primary"):
            extra = pipeline.qa_to_text(log["extra"], answers)
            if extra:
                with st.spinner("Adding your answers..."):
                    ex2, _, err = pipeline.extract(contact["id"], log["date"], extra, run_id=log["run_id"])
                if err:
                    show_error(err, log["run_id"], "e_more")
                    return
                log.update(ex=pipeline.merge(Extraction(**log["ex"]), ex2).model_dump(), raw=log["raw"] + "\n\n" + extra)
            log["step"] = "review"
            st.rerun()
        if b.button("Skip"):
            log["step"] = "review"
            st.rerun()
        return

    if step == "review":
        log_review(log, k, contact)


def discard_log():
    log = st.session_state.get("log", {})
    if log.get("created_contact"):
        db.delete_contact_if_empty(log["contact_id"])
    reset_log()


def log_start(log, k):
    st.subheader("Who did you meet?")
    st.caption("Orbit organizes your notes, and you check everything before it's saved.")
    whos = ["New person", "Someone I know"]
    if st.session_state.get("logwho") not in whos:
        st.session_state.pop("logwho", None)
    if "prefill_contact" in log:
        st.session_state["logwho"] = "Someone I know"
        st.session_state[f"who{k}"] = log.pop("prefill_contact")
    who = st.radio("Who", whos, key="logwho", horizontal=True, label_visibility="collapsed")
    contacts = db.list_contacts()
    names = {c["id"]: c["name"] for c in contacts}

    new, link_ids, cid = {}, [], None
    if who == "New person":
        new["name"] = st.text_input("Name", placeholder="Daniel Okafor")
        c1, c2, c3 = st.columns(3)
        new["how"] = c1.text_input("How you met", placeholder="Coffee chat, alumni call")
        d = c2.date_input("When did you talk?", value=date.today())
        new["intro"] = c3.selectbox("Who introduced you? (optional)", [None] + list(names),
                                    format_func=lambda x: "—" if x is None else names[x])
        for r in db.open_referrals_matching(new["name"]):
            if st.checkbox(f"This is the {r['name']} that {r['referrer_name']} recommended", key=f"lnk{k}{r['id']}"):
                link_ids.append(r["id"])
    else:
        ids = [c["id"] for c in contacts]
        if st.session_state.get(f"who{k}") not in ids:
            st.session_state.pop(f"who{k}", None)
        c1, c2 = st.columns([2, 1])
        cid = c1.selectbox("Who?", ids, index=None, key=f"who{k}", placeholder="Choose a person",
                           format_func=lambda x: names[x])
        d = c2.date_input("When did you talk?", value=date.today())
    mode = st.radio("How do you want to capture it?", [INPUT, GUIDE], horizontal=True)
    if mode == INPUT:
        notes = st.text_area("Your notes", key="notes_box", height=220, placeholder=NOTES_PLACEHOLDER)
    else:
        st.caption("Orbit will ask you five short questions. Skip any you don't remember.")

    if st.button("Continue", type="primary"):
        if who == "New person" and not new["name"].strip():
            st.warning("Add their name first.")
            return
        if who == "Someone I know" and cid is None:
            st.warning("Choose who you talked to.")
            return
        if mode == INPUT and not notes.strip():
            st.warning("Write a few notes first, or choose “Guide me with questions”.")
            return
        created = False
        if who == "New person":
            cid = db.add_contact(new["name"], how_met=new["how"], referred_by=new["intro"], status="contacted")
            created = True
            for rid in link_ids:
                db.link_referral(rid, cid)
            if new["intro"] and not link_ids:
                rid = db.add_referral(new["intro"], None, new["name"], f"Introduced by {names[new['intro']]}")
                db.link_referral(rid, cid)
        state = {"contact_id": cid, "date": d.isoformat(), "created_contact": created, "nonce": k}
        if mode == GUIDE:
            st.session_state["log"] = {**state, "step": "ask",
                                       "questions": pipeline.interview_questions(db.get_contact(cid))}
            st.rerun()
        with st.spinner("Reading your notes..."):
            ex, rid, err = pipeline.extract(cid, d.isoformat(), notes)
        if err:
            show_error(err, rid, "e_start")
            return
        extra = pipeline.missing_questions(ex, db.get_contact(cid))
        st.session_state["log"] = {**state, "step": "more" if extra else "review", "raw": notes,
                                   "ex": ex.model_dump(), "run_id": rid, "extra": extra}
        st.rerun()


def _clean(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def _editor(rows: list[dict], columns: list[str], key: str, config: dict | None = None) -> list[dict]:
    df = pd.DataFrame(rows, columns=columns)
    out = st.data_editor(df, key=key, num_rows="dynamic", hide_index=True,
                         column_config=config or {})
    return out.to_dict("records")


def log_review(log, k, contact):
    ex = log["ex"]
    n = contact["name"].split()[0]
    st.subheader("Check what Orbit understood")
    st.caption("Edit any cell, delete rows you don't want, or add rows for anything Orbit missed. Nothing is saved until you confirm.")
    for p in pipeline.validate_extraction(contact["id"], Extraction(**ex)):
        st.error(f"Will be skipped: {p}")
    if ex["needs_clarification"]:
        st.info("**Orbit wasn't sure about:**\n" + "\n".join(f"- {q}" for q in ex["needs_clarification"]))

    st.markdown(f"###### About {n}")
    a, b = st.columns(2)
    role = a.text_input("Role", value=ex["contact_updates"].get("role") or contact["role"] or "", key=f"role{k}")
    org = b.text_input("Organization", value=ex["contact_updates"].get("org") or contact["org"] or "", key=f"org{k}")
    tags = st.text_input("Career fields", value=db.norm_tags(db.tag_list(contact) + ex["career_tags"]), key=f"tags{k}")
    facts = _editor([{"Type": FACT_TYPES.get(f["type"], "Other"), "Detail": f["text"]} for f in ex["new_facts"]],
                    ["Type", "Detail"], f"facts{k}",
                    {"Type": st.column_config.SelectboxColumn(options=list(FACT_TYPES.values()), required=True, width="small"),
                     "Detail": st.column_config.TextColumn(width="large")})

    st.markdown("###### What you talked about")
    topics = _editor([{"Topic": t} for t in ex["topics"]], ["Topic"], f"topics{k}")
    threads = _editor([{"Open thread": t} for t in ex["open_threads"]], ["Open thread"], f"threads{k}")

    kind_heading("Promises", "Only things someone actually committed to")
    commits = _editor([{"Who": "You" if t["owner"] == "me" else n, "Promise": t["text"]}
                       for t in ex["new_tasks"] if t["kind"] == "commitment"], ["Who", "Promise"], f"com{k}",
                      {"Who": st.column_config.SelectboxColumn(options=["You", n], required=True, width="small")})
    kind_heading(f"Advice from {n}", "Things they suggested you do — optional, not promises")
    suggs = _editor([{"Suggestion": t["text"]} for t in ex["new_tasks"] if t["kind"] == "suggestion"],
                    ["Suggestion"], f"sug{k}")

    st.markdown("###### Recommended resources")
    res = _editor([{"Title": r["title"], "Note": r.get("note", "")} for r in ex["resources"]], ["Title", "Note"], f"res{k}")
    st.markdown("###### People they recommended")
    st.caption("Saved as recommendations. They join My Network only when you decide to reach out.")
    refs = _editor([{"Name": r["name"], "How the referral happened": r["context"]} for r in ex["referrals"]],
                   ["Name", "How the referral happened"], f"ref{k}")

    qs = db.list_questions()
    qtext = {q["id"]: q["text"] for q in qs}
    if qs:
        st.markdown("###### What this says about your topics")
        evid = _editor([{"Topic": qtext.get(e["question_id"], ""), "What they said": e["claim"], "Stance": e["stance"]}
                        for e in ex["evidence"] if e["question_id"] in qtext],
                       ["Topic", "What they said", "Stance"], f"ev{k}",
                       {"Topic": st.column_config.SelectboxColumn(options=list(qtext.values()), required=True),
                        "Stance": st.column_config.SelectboxColumn(options=["supports", "challenges", "nuance"], width="small")})
    else:
        evid = []

    facts_by_id = {f["id"]: f for f in db.list_facts(contact["id"])}
    tasks_by_id = {t["id"]: t for t in db.list_tasks(contact["id"], "open")}
    sup = [i for i in ex["superseded_fact_ids"] if i in facts_by_id]
    done = [i for i in ex["completed_task_ids"] if i in tasks_by_id]
    keep_sup, keep_done = [], []
    if sup:
        st.markdown("###### No longer true")
        st.caption("These will move to history, not be deleted.")
        keep_sup = [i for i in sup if st.checkbox(f"~~{facts_by_id[i]['text']}~~", True, key=f"sup{k}{i}")]
    if done:
        st.markdown("###### Done since last time")
        keep_done = [i for i in done if st.checkbox(f"{tasks_by_id[i]['text']}", True, key=f"dn{k}{i}")]

    st.divider()
    a, b = st.columns([2, 1])
    if a.button("Save conversation", type="primary"):
        q_by_text = {v: kk for kk, v in qtext.items()}
        confirmed = Extraction(
            contact_updates={"role": role.strip() or None, "org": org.strip() or None},
            career_tags=[],
            topics=[_clean(r["Topic"]) for r in topics if _clean(r["Topic"])],
            open_threads=[_clean(r["Open thread"]) for r in threads if _clean(r["Open thread"])],
            new_facts=[{"type": FACT_LABEL_TO_TYPE.get(r["Type"], "other"), "text": _clean(r["Detail"])}
                       for r in facts if _clean(r["Detail"])],
            superseded_fact_ids=keep_sup,
            new_tasks=[{"owner": "me" if r["Who"] == "You" else "them", "kind": "commitment", "text": _clean(r["Promise"])}
                       for r in commits if _clean(r["Promise"])] +
                      [{"owner": "me", "kind": "suggestion", "text": _clean(r["Suggestion"])}
                       for r in suggs if _clean(r["Suggestion"])],
            completed_task_ids=keep_done,
            resources=[{"title": _clean(r["Title"]), "note": _clean(r["Note"])} for r in res if _clean(r["Title"])],
            referrals=[{"name": _clean(r["Name"]), "context": _clean(r["How the referral happened"])}
                       for r in refs if _clean(r["Name"])],
            evidence=[{"question_id": q_by_text[r["Topic"]], "claim": _clean(r["What they said"]),
                       "stance": r["Stance"] if r["Stance"] in STANCE_ICON else "nuance"}
                      for r in evid if _clean(r["What they said"]) and r.get("Topic") in q_by_text],
            needs_clarification=ex["needs_clarification"],
        )
        db.update_profile(contact["id"], tags=tags, run_id=log["run_id"])   # exactly what the user left in the box
        eid = pipeline.apply_extraction(contact["id"], log["date"], log["raw"], confirmed, log["run_id"])
        with st.spinner("Saved. Working out what this conversation means..."):
            pipeline.conversation_outcome(contact["id"], eid, log["run_id"])
        reset_log()
        goto(MOMENTUM, momentum_eid=eid)
        st.rerun()
    b.button("Discard", on_click=discard_log, key="disc_rev")
    trace_link(log.get("run_id"), "tr_review")


# ================= MOMENTUM =================
def page_momentum():
    encs = list(reversed(db.list_encounters()))
    if not encs:
        st.subheader("Momentum")
        st.info("After you log a conversation, this is where you'll see what it means and how to continue.")
        st.button("Log a conversation", type="primary", on_click=goto, args=(LOG,))
        return
    ids = [e["id"] for e in encs]
    target = st.session_state.pop("momentum_eid", None)
    if target in ids:
        st.session_state["mom_sel"] = target
    elif st.session_state.get("mom_sel") not in ids:
        st.session_state["mom_sel"] = ids[0]
    enc_names = {e["id"]: f"{e['contact_name']} · {e['date']}" for e in encs}
    eid = st.selectbox("Conversation", ids, key="mom_sel", format_func=enc_names.get, label_visibility="collapsed")

    e = db.get_encounter(eid)
    contact = db.get_contact(e["contact_id"])
    n = contact["name"].split()[0]
    ins = db.get_insights(eid)
    st.subheader(f"{contact['name']} · {e['date']}")

    if not ins:
        st.warning("Orbit hasn't finished thinking about this conversation. Your saved records are safe.")
        if st.button("Try again", type="primary"):
            with st.spinner("Working it out..."):
                _, rid, err = pipeline.conversation_outcome(contact["id"], eid, pipeline.llm.new_run_id())
            if err:
                show_error(err, rid, "e_mom")
            else:
                st.rerun()
    else:
        # ---- 1. Understand: one summary card across the top ----
        with st.container(border=True):
            label("What Orbit understood")
            st.markdown(ins["understanding"])
            topics = (e.get("extracted") or {}).get("topics") or []
            st.caption((" · ".join(topics) + "  —  " if topics else "") +
                       f"{AI_NOTE} · written {ins['created_at'][:10]}. Statuses below are always current.")
            if ins["needs_review"]:
                st.warning(f"Some of this may be out of date. {ins.get('review_note') or ''}")
            trace_link(ins["run_id"], "tr_mom")

    sugg = db.list_followups(statuses=("open", "saved", "done", "dismissed", "replaced"), encounter_id=eid)
    commits = db.list_tasks(encounter_id=eid, kind="commitment")
    advice = db.list_tasks(encounter_id=eid, kind="suggestion")
    res = db.list_resources(encounter_id=eid)
    refs = db.list_referrals(encounter_id=eid)

    left, right = st.columns([1.1, 1], gap="large")
    # ---- 2. Do: real obligations first, then their advice, then Orbit's optional ideas ----
    with left:
        st.markdown("<div class='orbit-col-title'>Do</div><div class='orbit-col-sub'>What you owe, what they suggested, and Orbit's ideas</div>",
                    unsafe_allow_html=True)
        if commits:
            sub_label("Promises", "someone committed")
            for t in commits:
                render_task(t, f"mc{t['id']}", n)
        if advice:
            sub_label(f"Advice from {n}", "real, but optional")
            for t in advice:
                render_task(t, f"ma{t['id']}", n)
        if sugg:
            sub_label("Orbit's ideas", "AI, optional", ai=True)
            for f in sugg:
                render_suggestion(f, f"m{f['id']}", show_person=f["contact_id"] != contact["id"])
        if not (commits or advice or sugg):
            st.caption("Nothing to do from this conversation. That's fine.")

    # ---- 3. Explore: what to learn and who to meet ----
    with right:
        st.markdown("<div class='orbit-col-title explore'>Explore</div><div class='orbit-col-sub'>What to learn next and who to meet</div>",
                    unsafe_allow_html=True)
        shown = False
        if ins:
            for title, hint, items in (("Still unknown", "AI", ins["gaps"]), ("Worth exploring", "AI", ins["ideas"]),
                                       ("Next time, ask about", "AI", ins["ways_to_continue"])):
                if items:
                    shown = True
                    sub_label(title, hint, ai=True)
                    for x in items:
                        st.markdown(f"- {x}")
        if res:
            shown = True
            sub_label("Resources", f"mentioned by {n}")
            for r in res:
                st.markdown(f"- **{r['title']}**" + (f" — {r['note']}" if r["note"] else ""))
        if refs:
            shown = True
            sub_label("People recommended")
            for r in refs:
                render_referral(r, f"mr{r['id']}", show_referrer=False)
        if not shown:
            st.caption("Nothing new to explore from this conversation.")

    st.divider()
    a, b = st.columns(2)
    a.button(f"Open {n} in My Network", type="primary", on_click=goto, args=(NETWORK,), kwargs={"open_contact": contact["id"]})
    b.button("Log another conversation", on_click=lambda: (reset_log(), goto(LOG)))


# ================= MY NETWORK =================
def page_network():
    cid = st.session_state.get("open_contact")
    if cid and db.get_contact(cid):
        network_detail(cid)
    else:
        network_list()


def contact_card(c: dict, key: str):
    with st.container(border=True):
        st.markdown(f"**{c['name']}**")
        sub = " · ".join(x for x in [c["role"], c["org"]] if x)
        if sub:
            st.caption(sub)
        tags = db.tag_list(c)
        if tags:
            st.markdown(" ".join(f":blue-background[{t}]" for t in tags))
        last = db.last_encounter_date(c["id"])
        promises = len([t for t in db.list_tasks(c["id"], "open", kind="commitment")])
        ref = db.referral_for_contact(c["id"])
        bits = [f"Last talked {last}" if last else "No conversation yet"]
        if promises:
            bits.append(f"{promises} open promise{'s' if promises > 1 else ''}")
        if ref:
            bits.append(f"via {ref['referrer_name']}")
        st.caption(" · ".join(bits))
        st.button("Open", key=f"oc{key}", on_click=lambda: st.session_state.update(open_contact=c["id"]))


def network_list():
    st.subheader("My Network")
    contacts = db.list_contacts()
    if not contacts:
        st.info("Your network starts with one conversation.")
        st.button("Log a conversation", type="primary", on_click=goto, args=(LOG,))
        return
    a, b = st.columns([2, 1])
    q = a.text_input("Search", placeholder="Name, organization or field", label_visibility="collapsed").strip().lower()
    all_tags = sorted({t for c in contacts for t in db.tag_list(c)}, key=str.lower)
    field = b.selectbox("Field", ["All fields"] + all_tags, label_visibility="collapsed")

    def match(c):
        hay = " ".join([c["name"], c["role"] or "", c["org"] or "", c["tags"] or ""]).lower()
        return (not q or q in hay) and (field == "All fields" or field in db.tag_list(c))

    shown = [c for c in contacts if match(c)]
    groups = ([field] if field != "All fields" else all_tags) + ["Other"]
    for g in groups:
        members = [c for c in shown if (g in db.tag_list(c) if g != "Other" else not db.tag_list(c))]
        if not members:
            continue
        st.markdown(f"#### {g}")
        cols = st.columns(2)
        for i, c in enumerate(members):
            with cols[i % 2]:
                contact_card(c, f"{g}{c['id']}")
    if not shown:
        st.caption("No one matches that search.")

    refs = db.list_referrals()
    if refs:
        st.markdown("#### Introductions")
        pending = [r for r in refs if r["status"] == "suggested"]
        handled = [r for r in refs if r["status"] != "suggested"]
        if pending:
            label("Waiting for you")
            st.caption("People others suggested you meet. They join your network when you decide to reach out.")
            for r in pending:
                render_referral(r, f"nl{r['id']}")
        if handled:
            label("Already followed up")
            for r in handled:
                a, b = st.columns([5, 1])
                a.markdown(f"{r['referrer_name']} → **{r['name']}** · {referral_stage(r)}")
                if r.get("contact_id"):
                    b.button("Open", key=f"ih{r['id']}", type="tertiary",
                             on_click=lambda cid=r["contact_id"]: st.session_state.update(open_contact=cid))


def network_detail(cid: int):
    c = db.get_contact(cid)
    n = c["name"].split()[0]
    st.button("← My Network", type="tertiary", on_click=lambda: st.session_state.pop("open_contact", None))
    st.subheader(c["name"])
    sub = " · ".join(x for x in [c["role"], c["org"]] if x)
    if sub:
        st.caption(sub)
    tags = db.tag_list(c)
    if tags:
        st.markdown(" ".join(f":blue-background[{t}]" for t in tags))
    ref = db.referral_for_contact(cid)
    last = db.last_encounter_date(cid)
    meta = []
    if c.get("how_met"):
        meta.append(f"Met: {c['how_met']}")
    if ref:
        meta.append(f"Introduced by {ref['referrer_name']}")
    meta.append(f"Last conversation: {last}" if last else "No conversation logged yet")
    st.markdown(" · ".join(meta))

    a, b, s = st.columns([1.6, 1.2, 1.4])
    a.button("Log a conversation", type="primary",
             on_click=lambda: (reset_log(), st.session_state["log"].update(prefill_contact=cid), goto(LOG)))
    statuses = ["contacted", "connected"]
    cur = c.get("status") if c.get("status") in statuses else "connected"
    new_status = s.selectbox("Status", statuses, index=statuses.index(cur), key=f"st{cid}",
                             format_func=lambda x: {"contacted": "Contacted", "connected": "Connected"}[x],
                             label_visibility="collapsed")
    if new_status != cur:
        db.set_contact_status(cid, new_status)
        st.rerun()
    with b.popover("Edit profile"):
        role = st.text_input("Role", c["role"] or "", key=f"er{cid}")
        org = st.text_input("Organization", c["org"] or "", key=f"eo{cid}")
        tg = st.text_input("Career fields", c["tags"] or "", key=f"et{cid}")
        how = st.text_input("How you met", c.get("how_met") or "", key=f"eh{cid}")
        if st.button("Save profile", key=f"sp{cid}"):
            db.update_profile(cid, role=role, org=org, tags=tg, how_met=how)
            st.rerun()

    t1, t2, t3 = st.tabs(["Where Things Stand", "Explore This Connection", "Your History Together"])
    with t1:
        where_things_stand(cid, c, n)
    with t2:
        explore(cid, c, n)
    with t3:
        history(cid, c, n)


def where_things_stand(cid, c, n):
    state = db.get_connection_state(cid)
    with st.container(border=True):
        if state:
            st.write(state["summary"])
            if state["keep_in_mind"]:
                st.markdown("**Keep in mind**")
                for x in state["keep_in_mind"]:
                    st.markdown(f"- {x}")
            st.caption(f"{AI_NOTE} · updated {state['updated_at'][:10]}")
            if state["stale"]:
                st.info("Some details changed since this summary was written.")
            if st.button("Refresh summary", key="rsum", type="primary" if state["stale"] else "secondary"):
                with st.spinner("Rewriting..."):
                    _, rid, err = pipeline.refresh_summary(cid)
                if err:
                    show_error(err, rid, "e_rs")
                else:
                    st.rerun()
            trace_link(state["run_id"], "tr_state")
        else:
            st.caption("No summary yet.")
            if db.list_encounters(cid) and st.button("Write summary", key="wsum"):
                with st.spinner("Writing..."):
                    pipeline.refresh_summary(cid)
                st.rerun()

    commits = db.list_tasks(cid, kind="commitment")
    open_c = [t for t in commits if t["status"] == "open"]
    kind_heading("Promises", "Someone committed to it")
    if open_c:
        for t in open_c:
            render_task(t, f"wc{t['id']}", n)
    else:
        st.caption("Nothing outstanding." if commits else "No promises yet.")

    advice = [t for t in db.list_tasks(cid, kind="suggestion") if t["status"] == "open"]
    if advice:
        kind_heading(f"Advice from {n}", "What they suggested you do — real, but optional")
        for t in advice:
            render_task(t, f"wa{t['id']}", n)

    kind_heading("Orbit's ideas", "AI suggestions — optional", ai=True)
    sugg = [f for f in db.list_followups(cid) if f["kind"] != "give_back"]
    if sugg:
        for f in sugg:
            render_suggestion(f, f"ws{f['id']}", show_person=False)
    else:
        st.caption("Nothing extra to do right now.")
    if db.list_encounters(cid) and st.button("Refresh Orbit's ideas", key="rsug"):
        with st.spinner("Thinking about what's useful now..."):
            _, rid, err = pipeline.refresh_suggestions(cid)
        if err:
            show_error(err, rid, "e_rsg")
        else:
            st.rerun()
    st.caption("Kept ideas stay when you refresh. Dismissed ones won't come back without new context.")

    st.markdown("#### What you know")
    src_badge = {"conversation": "from a conversation", "user_added": "added by you", "impression": "your impression"}
    for f in db.list_facts(cid):
        badge = src_badge.get(f.get("source") or "conversation", "")
        if f.get("edited_at") and (f.get("source") or "conversation") == "conversation":
            badge += " · corrected by you"
        with st.expander(f["text"]):
            st.caption(f"{FACT_TYPES.get(f['type'], 'Open thread' if f['type'] == 'open_thread' else f['type'])} · "
                       f"{badge} · {f['encounter_date'] or f['created_at'][:10]}")
            action = st.radio("Change", ["Correct it (it was wrong)", "It changed (keep history)", "Remove it"],
                              key=f"fa{f['id']}", horizontal=True, label_visibility="collapsed")
            txt = "" if action == "Remove it" else st.text_input("New text", f["text"], key=f"ft{f['id']}")
            if st.button("Apply", key=f"fb{f['id']}"):
                if action.startswith("Correct"):
                    db.correct_fact(f["id"], txt)
                elif action.startswith("It changed"):
                    db.update_fact(f["id"], txt)
                else:
                    db.remove_fact(f["id"])
                with st.spinner("Updating the summary..."):
                    pipeline.refresh_summary(cid)
                st.rerun()
    with st.expander("Add something"):
        kind = st.radio("What is it?", ["Something Orbit missed", "My impression"], horizontal=True, key=f"ak{cid}")
        ftype = st.selectbox("Type", list(FACT_TYPES.values()), key=f"aty{cid}")
        text = st.text_input("Detail", key=f"atx{cid}")
        if st.button("Add", key=f"ab{cid}") and text.strip():
            db.add_fact(cid, None, FACT_LABEL_TO_TYPE[ftype], text.strip(), "manual",
                        source="user_added" if kind == "Something Orbit missed" else "impression")
            with st.spinner("Updating the summary..."):
                pipeline.refresh_summary(cid)
            st.rerun()


def explore(cid, c, n):
    ev = db.list_evidence(contact_id=cid)
    st.markdown("#### What you're exploring")
    if ev:
        for q in dict.fromkeys(x["question"] for x in ev):
            st.markdown(f"**{q}**")
            for x in ev:
                if x["question"] == q:
                    st.markdown(f"{STANCE_ICON[x['stance']]} {x['claim']} · <small>{x['encounter_date']}</small>",
                                unsafe_allow_html=True)
    else:
        st.caption(f"Nothing from {n} on your questions yet.")

    res = db.list_resources(cid)
    if res:
        st.markdown("#### Resources")
        for r in res:
            st.markdown(f"- **{r['title']}**" + (f" — {r['note']}" if r["note"] else "") + f" · mentioned by {n} on {r['encounter_date']}")

    ins = db.latest_insights(cid)
    if ins and (ins["ideas"] or ins["gaps"] or ins["ways_to_continue"]):
        st.markdown("#### Ideas and open questions")
        for title, items in (("Worth exploring", ins["ideas"]), ("Still unknown", ins["gaps"]),
                             ("Next time, you could ask about", ins["ways_to_continue"])):
            for x in items:
                st.markdown(f"- **{title}:** {x}")
        st.caption(f"{AI_NOTE} · from your conversation on {db.get_encounter(ins['encounter_id'])['date']}")
        if ins["needs_review"]:
            st.warning(f"May be out of date. {ins.get('review_note') or ''}")

    threads = [f for f in db.list_facts(cid) if f["type"] == "open_thread"]
    if threads:
        st.markdown("#### Unfinished threads")
        for f in threads:
            st.markdown(f"- {f['text']}")

    gives = db.list_followups(cid, statuses=("open", "saved"))
    gives = [f for f in gives if f["kind"] == "give_back"]
    kind_heading("Ways to give back", "Orbit's ideas — optional", ai=True)
    if gives:
        for f in gives:
            render_suggestion(f, f"xg{f['id']}")
    else:
        st.caption("No give-back ideas right now.")

    st.markdown("#### People & introductions")
    ref = db.referral_for_contact(cid)
    if ref:
        st.markdown(f"Introduced by **{ref['referrer_name']}**" + (f" — {ref['context']}" if ref.get("context") else ""))
        st.button(f"Open {ref['referrer_name'].split()[0]}", key="opref", type="tertiary",
                  on_click=lambda: st.session_state.update(open_contact=ref["referrer_contact_id"]))
    refs = db.list_referrals(referrer_id=cid)
    for r in refs:
        render_referral(r, f"xr{r['id']}", show_referrer=False)
    if not ref and not refs:
        st.caption("No introductions yet.")


def history(cid, c, n):
    encs = list(reversed(db.list_encounters(cid)))
    if not encs:
        st.caption("No conversations logged yet.")
    for e in encs:
        full = db.get_encounter(e["id"])
        with st.expander(e["date"]):
            st.markdown("**Your notes**")
            st.write(e["raw_text"])
            x = full["extracted"]
            if x:
                st.markdown("**What you confirmed**")
                if x.get("topics"):
                    st.markdown("Topics: " + " · ".join(x["topics"]))
                for f in x.get("new_facts", []):
                    st.markdown(f"- {f['text']}")
                for t in x.get("new_tasks", []):
                    st.markdown(f"- {'Promise' if t['kind'] == 'commitment' else 'Suggestion'}: {t['text']}")
                for r in x.get("referrals", []):
                    st.markdown(f"- Recommended: {r['name']}")
            st.button("Open this conversation's Momentum", key=f"hm{e['id']}", type="tertiary",
                      on_click=goto, args=(MOMENTUM,), kwargs={"momentum_eid": e["id"]})

    old = db.list_facts(cid, ("superseded",))
    if old:
        st.markdown("#### Previously true")
        for f in old:
            st.markdown(f"- ~~{f['text']}~~ · {f['encounter_date'] or f['created_at'][:10]}")
    finished = [t for t in db.list_tasks(cid) if t["status"] != "open"]
    fsugg = db.list_followups(cid, statuses=("done", "dismissed"))
    if finished or fsugg:
        st.markdown("#### Finished and set aside")
        for t in finished:
            render_task(t, f"hf{t['id']}", n)
        for f in fsugg:
            render_suggestion(f, f"hs{f['id']}")


# ================= BEHIND THE SCENES (developer) =================
def page_trace():
    st.subheader("Behind the scenes")
    st.caption("Every model call: what it saw, what it returned, and what got written to memory.")
    runs = db.list_runs()
    if not runs:
        st.info("No model calls yet.")
        return
    run_ids = list(dict.fromkeys(r["run_id"] for r in runs))

    def run_label(rid):
        steps = [r for r in runs if r["run_id"] == rid]
        bad = any(r["validation_errors"] for r in steps)
        return f"{'FAILED' if bad else 'ok'} · {rid} · {' → '.join(r['step'] for r in reversed(steps))} · {steps[-1]['created_at']}"

    pre = st.session_state.get("trace_run")
    rid = st.selectbox("Run", run_ids, index=run_ids.index(pre) if pre in run_ids else 0, format_func=run_label)
    for r in reversed([r for r in runs if r["run_id"] == rid]):
        with st.container(border=True):
            st.markdown(f"**{r['step']}** · prompt `{r['prompt_version']}` · `{r['model']}` · {r['latency_ms']} ms")
            if r["validation_errors"]:
                st.error(r["validation_errors"])
            with st.expander("Input context (what the model saw)"):
                st.json(json.loads(r["input_context"] or "{}"))
            with st.expander("Full prompt"):
                st.code(r["prompt"], language="markdown")
            with st.expander("Raw model output"):
                st.code(r["raw_output"] or "", language="json")
            if r["parsed_output"]:
                with st.expander("Parsed output"):
                    st.json(json.loads(r["parsed_output"]))
    writes = db.list_memory_writes(rid)
    st.markdown("##### Memory writes in this run")
    for w in writes or []:
        st.markdown(f"- `{w['action']}` {w['detail']}")
    if not writes:
        st.caption("None.")


{LOG: page_log, MOMENTUM: page_momentum, NETWORK: page_network, TRACE: page_trace}[st.session_state["page"]]()

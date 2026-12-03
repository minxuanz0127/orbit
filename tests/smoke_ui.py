"""Render every page of app.py against demo data using a fake Streamlit, to catch runtime errors
(NameError, TypeError, bad keys) without a browser. Not a visual test.
Run:  python3 tests/smoke_ui.py"""
import datetime
import importlib
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["ORBIT_MOCK"] = "1"
os.environ["ORBIT_DB"] = os.path.join(tempfile.mkdtemp(), "smoke.db")


class State(dict):
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


class Fake:
    """Accepts any Streamlit call. Widgets return neutral values; buttons are never 'clicked'."""

    def __init__(self, state):
        self.session_state = state
        self.column_config = self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __call__(self, *a, **k):
        return self

    def __getattr__(self, name):
        def f(*a, **k):
            if name in ("columns", "tabs"):
                n = a[0] if a else 1
                n = len(n) if isinstance(n, (list, tuple)) else n
                return [Fake(self.session_state) for _ in range(n)]
            if name in ("container", "expander", "popover", "spinner", "form", "sidebar"):
                return Fake(self.session_state)
            if name in ("button", "toggle", "form_submit_button"):
                return False
            if name == "checkbox":
                return k.get("value", a[1] if len(a) > 1 else False)
            if name in ("text_input", "text_area"):
                key = k.get("key")
                if key and key in self.session_state:
                    return self.session_state[key]
                return k.get("value", a[1] if len(a) > 1 else "")
            if name in ("selectbox", "radio", "segmented_control"):
                opts = list(a[1]) if len(a) > 1 else list(k.get("options", []))
                key = k.get("key")
                if key and key in self.session_state:
                    return self.session_state[key]
                idx = k.get("index", 0)
                return opts[idx] if (opts and idx is not None) else None
            if name == "date_input":
                return k.get("value", datetime.date.today())
            if name == "data_editor":
                return a[0]
            if name in ("rerun", "stop"):
                raise SystemExit
            return Fake(self.session_state)
        return f


state = State()
sys.modules["streamlit"] = Fake(state)

from core import db, pipeline  # noqa: E402
from core.seed import load_demo  # noqa: E402

load_demo()
alex = db.find_contact_by_name("Alex Chen")["id"]
priya = db.find_contact_by_name("Priya Nair")["id"]
ex, rid, _ = pipeline.extract(alex, "2026-12-01", "notes")

SCENARIOS = {
    "Log (start)": dict(page="Log"),
    "Log (someone I know, prefilled)": dict(page="Log", log={"step": "start", "prefill_contact": alex}),
    "Log (guided questions)": dict(page="Log", log={"step": "ask", "contact_id": alex, "date": "2026-12-01",
                                                    "questions": pipeline.interview_questions(db.get_contact(alex)), "nonce": "x"}),
    "Log (follow-up questions)": dict(page="Log", log={"step": "more", "contact_id": alex, "date": "2026-12-01", "raw": "n",
                                                       "ex": ex.model_dump(), "run_id": rid, "extra": ["Q?"], "nonce": "x"}),
    "Log (review)": dict(page="Log", log={"step": "review", "contact_id": alex, "date": "2026-12-01", "raw": "n",
                                          "ex": ex.model_dump(), "run_id": rid, "nonce": "x"}),
    "Momentum (latest)": dict(page="Momentum"),
    "Momentum (Alex)": dict(page="Momentum", momentum_eid=db.list_encounters(alex)[0]["id"]),
    "My Network (list)": dict(page="My Network"),
    "My Network (Alex)": dict(page="My Network", open_contact=alex),
    "My Network (Priya)": dict(page="My Network", open_contact=priya),
    "Behind the scenes": dict(page="Behind the scenes", dev=True),
}

failures = 0
app = None
for name, st_state in SCENARIOS.items():
    state.clear()
    state.update(st_state)
    try:
        if app is None:
            app = importlib.import_module("app")
        else:
            importlib.reload(app)
        print("PASS", name)
    except SystemExit:
        print("PASS", name, "(rerun requested)")
    except Exception:
        failures += 1
        print("FAIL", name)
        traceback.print_exc(limit=3)
print("\nAll pages rendered" if not failures else f"\n{failures} page(s) failed")
sys.exit(1 if failures else 0)

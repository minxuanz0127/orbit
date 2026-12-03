# 🪐 Orbit — a networking companion for students

**A conversation is the starting point. The relationship is what grows.**

Orbit helps university students and recent graduates remember what mattered in a coffee chat, see what to explore next, and grow each connection over time. Log a conversation (messy notes or guided questions), check what Orbit understood, and see what it means: next steps, career-question answers, resources, people recommended, and ways to give back.

Design decisions, test cases and the engineering investigation are in [`docs/design.md`](docs/design.md).

## Three pages

| Page | What it's for |
| --- | --- |
| **Log** (home) | New person / someone you know / just add a contact. Notes or "Ask me questions". Editable review — edit, delete, add — before anything is saved. |
| **Momentum** | What one saved conversation means and how to continue. A dated AI snapshot, with promise, suggestion and referral statuses always shown live. |
| **My Network** | Searchable people grouped by career field, introductions, and recommendations. Each person opens into **Where Things Stand · Explore This Connection · Your History Together**. |

Developer mode (sidebar) adds **Behind the scenes**: every model call with its prompt, context, output and the memory writes it caused.

## How data flows

```
notes / answers ─▶ extract (LLM) ─▶ missing-info check (code) ─▶ user review ─▶ structured records (code)
                                                                                     │
                                         conversation_outcome (LLM) ◀────────────────┘
                                           ├─ encounter_insights   → Momentum snapshot (dated)
                                           ├─ connection_state     → relationship summary (cached, versioned)
                                           └─ followups            → optional suggestions (never obligations)
```

- **Structured records are the source of truth** (contacts, encounters, facts, tasks, resources, evidence, referrals). AI text is a cache.
- **History is never overwritten**: encounters are immutable; changed facts are superseded; removed facts are soft-deleted; every write is in `memory_writes`.
- **Correct / Add / Update / Remove** facts are distinct. Corrections flag dependent AI suggestions and Momentum snapshots for review.
- **Referrals are not contacts** until you choose to add them: Recommended → Contacted → Connected, with the introducer always linked.
- **Status changes never call the model.** They bump the person's `memory_version`, so a stale summary shows a Refresh button.

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# open .streamlit/secrets.toml and paste your Gemini API key (free at Google AI Studio)
streamlit run app.py
```

In the sidebar, open **Demo and developer** and click **Reset demo data** to start with Sarah's example network. Without an API key the app runs in **mock mode** (placeholder outputs, useful only to click around).

## Project layout

| Path | What it does |
| --- | --- |
| `app.py` | Streamlit UI: Log, Momentum, My Network, Behind the scenes (developer) |
| `core/db.py` | SQLite schema, memory reads/writes, context builders, deterministic question status |
| `core/schemas.py` | JSON contracts for every LLM step |
| `core/prompts.py` | Versioned prompts |
| `core/llm.py` | Gemini client + tracing |
| `core/pipeline.py` | Orchestration and validation |
| `core/seed.py` | Fictional demo data and sample notes |
| `tests/test_scenario.py` | Alex → Daniel end-to-end data-flow test (mock mode): `python3 tests/test_scenario.py` |

## Known limitations (v0 baseline)

- One model attempt per step for malformed output (transient API errors are retried).
- No web research; who someone is always stays user-confirmed.
- Single user, local SQLite (hosted version will use Supabase). Older databases are upgraded automatically on start, after a backup is saved in `data/`.
- All demo people and organisations are fictional.

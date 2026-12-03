"""Demo data: Sarah, a recent econ graduate exploring AI policy careers. All people and organisations are fictional.
Dates are relative to today. AI-written parts of the demo (summaries, insights, suggestions) are hand-written
placeholders marked with run_id 'seed' so they are easy to tell apart from real model output in traces."""
from datetime import date, timedelta

from . import db


def d(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


ALEX_NOTES = """Coffee with Alex Chen (AI governance researcher, Center for Responsible Compute). He started in an econ PhD program and switched into AI governance after 2 years — said his econ training (incentives, causal inference) is honestly what got him hired, nobody expected him to code. He works on AI evaluation methods now. Recommended an online course on AI model evaluation. Said I should talk to Daniel Okafor, a researcher he knows who works on evals. I said I'd send him my undergrad research paper on automation and labor markets. Heads up: he's swamped until mid-January because of a grant deadline, prefers short emails. He also mentioned he's thinking about moving to a government role next year."""

PRIYA_NOTES = """Video call with Priya Nair, public policy manager at Lumen Labs (tech company). She said company policy teams move way faster than think tanks — more meetings with engineers and legal, almost no publishing. Most of her colleagues have law or public policy degrees; she was pretty direct that econ alone without some technical literacy would be hard to get hired on her team. She suggested I practice by writing a 1-page memo on a current AI bill. She's organizing a student panel on AI policy careers in the spring and asked if I knew student groups who might want to co-host."""

# Sample inputs for the notes box on the Log page
SAMPLE_NOTES = {
    "Alex · first chat": ALEX_NOTES,
    "Alex · second chat": """Second coffee with Alex. I sent him my paper last week and he liked the labor-market section. Big news: he accepted the government job, starts in February at a federal science agency. Told him I finished 2 modules of the eval course. He suggested I look at how agencies write AI procurement guidelines.""",
    "Daniel · messy": """eval ppl rare in policy!! no CS degree needed but have to be comfortable reading technical papers. he's running a public workshop on evaluating AI models late jan, open to anyone into eval methods. he'll look at my AI bill memo if I write one""",
    "Minimal": """Met John at the career fair, nice guy.""",
}


def load_demo() -> None:
    db.reset_db()
    q1 = db.add_question("Getting into AI governance from economics")
    q2 = db.add_question("Think tank vs. tech company policy roles")
    q3 = db.add_question("Skills to build in the next 6 months")

    # --- Alex: met ~4 weeks ago, recommended Daniel ---
    alex = db.add_contact("Alex Chen", "AI governance researcher", "Center for Responsible Compute",
                          how_met="Coffee chat after a USC policy panel", tags="AI policy, AI evaluation",
                          status="connected", run_id="seed")
    e1 = db.add_encounter(alex, d(-28), ALEX_NOTES, "seed", extracted={"topics": ["econ to AI governance", "AI evaluation"]})
    f_busy = db.add_fact(alex, e1, "boundary", "Very busy until mid-January (grant deadline); prefers short emails", "seed")
    db.add_fact(alex, e1, "career", "Moved from an economics PhD program into AI governance research after 2 years", "seed")
    f_eval = db.add_fact(alex, e1, "interest", "Works on AI evaluation methods", "seed")
    db.add_fact(alex, e1, "career", "Considering a move to a government role next year", "seed")
    db.add_task(alex, e1, "me", "commitment", "Send Alex my undergrad research paper on automation and labor markets", "seed")
    db.add_task(alex, e1, "me", "suggestion", "Take an online course on AI model evaluation", "seed")
    db.add_resource(e1, alex, "Online course on AI model evaluation", "A starting point for eval methods", "seed")
    db.add_referral(alex, e1, "Daniel Okafor", "Researcher who works on AI evaluations; Alex suggested talking to him", "seed")
    db.add_evidence(q1, e1, alex, "Alex moved from economics into AI governance; econ training (incentives, causal inference) got him hired", "supports", "seed")
    db.add_evidence(q3, e1, alex, "Understanding how AI models are evaluated is a useful skill to build", "nuance", "seed")
    db.save_insights(e1, alex, "seed", """Alex is an AI governance researcher who made the same move you're considering — from economics into AI policy. You talked about how he made the switch, what he works on now, and what you could do next. The most useful part was hearing that his economics training, not coding, is what got him hired.

- An economics path into AI governance is realistic: incentives and causal inference were his selling points.
- Understanding how AI models are evaluated is a concrete skill worth building next.
- He recommended an online course on AI evaluation as a starting point.
- He opened a door to Daniel Okafor, who works on evaluations.""",
                     ["Evaluation methods as a bridge between economics and technical AI policy"],
                     ["How government AI roles differ from research roles"],
                     ["Ask how his econ training shows up in day-to-day evaluation work"], [], False)
    db.save_connection_state(alex, "Alex is an AI governance researcher who moved over from economics, which makes him a useful example for your own path. He works on AI evaluation and recommended both a course and his colleague Daniel. He is weighing a move into government.",
                             ["Busy until mid-January; keep messages short"], "seed", db.memory_version(alex))
    db.add_followup(alex, "acted_on_advice", "Tell Alex what you're learning from the eval course",
                    "He recommended it; reporting back is a natural reason to reconnect", timing_label="After mid-January",
                    source_contact_id=alex, encounter_id=e1, run_id="seed", based_on_fact_ids=[f_busy, f_eval])

    # --- Priya: met ~2 weeks ago ---
    priya = db.add_contact("Priya Nair", "Public policy manager", "Lumen Labs", how_met="Alumni video call",
                           tags="AI policy, Tech industry", status="connected", run_id="seed")
    e2 = db.add_encounter(priya, d(-14), PRIYA_NOTES, "seed", extracted={"topics": ["company policy teams", "hiring"]})
    db.add_fact(priya, e2, "career", "Leads public policy work at a tech company; most colleagues have law or public policy degrees", "seed")
    f_panel = db.add_fact(priya, e2, "interest", "Organizing a student panel on AI policy careers in the spring; looking for student groups to co-host", "seed")
    db.add_task(priya, e2, "me", "suggestion", "Write a 1-page memo on a current AI bill for practice", "seed")
    db.add_evidence(q1, e2, priya, "Economics alone, without some technical literacy, would be hard to get hired on her team", "challenges", "seed")
    db.add_evidence(q2, e2, priya, "Company policy teams move faster than think tanks, with more meetings and almost no publishing", "supports", "seed")
    db.add_evidence(q3, e2, priya, "Writing short policy memos on current AI bills is good practice", "supports", "seed")
    db.save_insights(e2, priya, "seed", """Priya leads policy work at a tech company and gave you a candid view of how industry policy teams work and hire. You talked about the pace of company policy work, who gets hired, and how to practise.

- Company policy teams move faster than think tanks, with more meetings with engineers and legal and almost no publishing.
- She was direct that economics alone, without some technical literacy, would be hard to get hired on her team — a different view from Alex's.
- Writing short policy memos on current AI bills is the practice she recommends.
- She is planning a student panel in the spring, which is a natural way to help her back.""",
                     ["Whether a short technical course would close the gap Priya described"],
                     ["What 'technical literacy' means in practice for her team's hiring"],
                     ["Share your memo and ask what a hiring manager would look for"], [], False)
    db.save_connection_state(priya, "Priya leads policy work at a tech company and offered a direct view of how industry policy teams hire. She suggested a practical exercise and is planning a student panel in the spring.",
                             ["Appreciates directness"], "seed", db.memory_version(priya))
    db.add_followup(priya, "acted_on_advice", "Share your practice memo with Priya once it's written",
                    "She suggested the exercise; showing her the result is a natural reason to follow up",
                    timing_label="Once your memo is ready", source_contact_id=priya, encounter_id=e2, run_id="seed")
    db.add_followup(priya, "give_back", "Suggest student groups that could co-host Priya's panel",
                    "She asked if you knew any — an easy way to give back", timing_label="Whenever it fits",
                    source_contact_id=priya, encounter_id=e2, run_id="seed", based_on_fact_ids=[f_panel])

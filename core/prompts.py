"""Prompts for each LLM step. Bump the version string whenever a prompt changes,
so traces and eval results can be tied to the exact prompt that produced them."""

SYSTEM = (
    "You are Orbit, an assistant that helps university students and recent graduates turn coffee chats "
    "into lasting professional relationships. You work only from the information you are given. Never invent "
    "facts about people, organisations, events or resources. If something is not in the input, it is unknown."
)

EXTRACT_V = "v1.1"
EXTRACT = """
The student wrote notes (and possibly answers to follow-up questions) after a conversation with the person
in `contact_memory`. Extract structured updates from `notes`.
- "me" means the student; "them" means the person.
- contact_updates: role or organisation only if the notes state them.
- career_tags: 1-3 short career fields this person works in (e.g. "AI policy", "AI evaluation").
- topics: what the conversation covered, a few words each.
- new_facts: new information about the person (career, preferences, boundaries such as busy periods,
  interests, what they are working on, personal details they shared). If the student is only guessing
  or giving an impression, use type "user_assumption".
- superseded_fact_ids: ids from contact_memory.current_facts that the new information replaces.
- new_tasks: commitments (someone explicitly promised to do something) vs suggestions (optional ideas).
- completed_task_ids: ids from contact_memory.open_tasks that the notes say are done.
- resources: courses, papers, events, organisations or tools that were recommended or mentioned.
- referrals: people the person suggested the student talk to, with who they are and how the referral happened.
- open_threads: unfinished discussions or questions worth picking up next time.
- evidence: what the conversation says about any of `career_questions` (short topics the student is exploring; use their ids).
- needs_clarification: anything ambiguous or uncertain the student should check.
Only include what the notes support. Use empty lists when nothing applies.
"""

_SUMMARY_RULES = """
- summary: where the relationship stands now, in 3-5 sentences: who they are to the student, what has happened
  across conversations, and what is worth knowing. Prefer the most recent information; when something changed,
  say what it is now. Do NOT mention whether tasks or promises are done or outstanding — those are shown live
  elsewhere and would go out of date.
- keep_in_mind: preferences, boundaries and context that should shape how and when the student reaches out.
- Facts with source "user_added" or "impression", or edited_by_student = true, come from the student and
  override anything that contradicts them.
"""

_SUGGESTION_RULES = """
- suggestions: optional ACTIONS that grow the relationship (contacting someone, sharing something, reporting back).
  They are NOT obligations. Do not restate promises or the person's own advice — every open_task is already shown
  to the student. Kinds:
    thank_you (soon after a conversation; mention something specific they said),
    acted_on_advice (report back what the student did with their advice),
    close_loop (if someone introduced the student to this person, thank the introducer),
    give_back (something the student could share or offer — to this person or to someone in `other_contacts`
      — that matches what that person cares about),
    reconnect (a natural reason to get back in touch later).
  Every suggestion needs a specific reason grounded in memory, and based_on_fact_ids listing the facts it relies on.
  Respect keep_in_mind: if someone is busy, the timing must wait. Most suggestions should have no deadline.
  Do not repeat anything in saved_suggestions or done_or_dismissed_suggestions unless there is genuinely new
  context. Write a draft only for thank_you and close_loop (2-3 sentences, in the student's voice).
  Rank with priority (1 = most worthwhile).
- no_action_needed: true if nothing is genuinely useful right now. Suggesting nothing is fine.
"""

CONVERSATION_OUTCOME_V = "v2.2 (E1 revised + E2)"
CONVERSATION_OUTCOME = """
The student just logged the conversation `just_logged_encounter_id` with the person in `contact_memory`.
Explain what this conversation means and how to continue, and refresh the long-term relationship view.
- understanding: a detailed summary of this conversation for the student. Start with a short paragraph
  (3-5 sentences): who this person is to the student, what you talked about, and what was most useful.
  Then 3-5 markdown bullet points with the key takeaways. Where the conversation speaks to one of
  `career_questions` (the student's topics), weave that into the takeaways in plain words — say what it adds
  or where it disagrees with earlier views — but do not list the topics one by one.
- ideas, gaps and ways_to_continue are about LEARNING, not doing. Never restate the person's advice, a promise,
  or anything in suggestions — those are shown separately.
  ideas: career directions or questions from this conversation worth thinking about.
  gaps: what the student still doesn't know that this person or their network could help with.
  ways_to_continue: natural topics or angles for a next conversation with this person.
- question_updates: for each of `career_questions` this conversation helped with, one short note.
""" + _SUMMARY_RULES + _SUGGESTION_RULES + """
- connection_candidates (E1): other people in the student's network whom this conversation may matter to,
  found by code (matched_on says why). For EACH candidate, add one entry to candidate_decisions:
    "suggest" -> worth doing now;
    "not_now" -> worth doing, but their constraints say wait;
    "not_relevant" -> the match is superficial.
  For "suggest" and "not_now" you MUST fill that decision's `suggestion` (usually give_back or close_loop) with
  with_person = that name and based_on_fact_ids listing the candidate's fact ids it relies on. For "not_now",
  the timing_label says when (e.g. "After mid-January"). A decision without its suggestion is an error.
  Put a candidate's suggestion ONLY inside their decision, not also in `suggestions`.
  A candidate's `constraints` (busy periods, preferences) decide WHEN and HOW: if one applies, the suggestion's
  timing_label must respect it and its based_on_fact_ids must include that constraint's id.
- open_suggestions (E2): ideas already shown to the student for this relationship. Keep them unless this
  conversation makes one outdated. List outdated ids in replaced_suggestion_ids (it was done, it became a promise,
  or a new suggestion replaces it). Do not repeat an open suggestion that is still valid. Listing nothing is fine.
""" + "\n`today` is the current date. Everything you write is a clearly labelled AI suggestion; never present it as verified external research.\n"

RELATIONSHIP_SUMMARY_V = "v1"
RELATIONSHIP_SUMMARY = """
The student changed what Orbit knows about the person in `contact_memory`. Rewrite the relationship view.
""" + _SUMMARY_RULES + "\n`today` is the current date.\n"

RELATIONSHIP_UPDATE_V = "v1.1"
RELATIONSHIP_UPDATE = """
Refresh the relationship view and suggestions for the person in `contact_memory`, based on everything known now.
""" + _SUMMARY_RULES + _SUGGESTION_RULES + "\n`today` is the current date.\n"

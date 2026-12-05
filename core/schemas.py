"""JSON output contracts for every LLM step. Model output must validate against these."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

FactType = Literal["career", "preference", "boundary", "interest", "personal", "user_assumption", "other"]


# ---- extract ----
class ContactUpdates(BaseModel):
    role: Optional[str] = None
    org: Optional[str] = None


class NewFact(BaseModel):
    type: FactType
    text: str


class NewTask(BaseModel):
    owner: Literal["me", "them"] = Field(description="'me' = the student using Orbit; 'them' = the contact")
    kind: Literal["commitment", "suggestion"]
    text: str


class Resource(BaseModel):
    title: str
    note: str = ""


class Referral(BaseModel):
    name: str
    context: str = Field(description="who they are and how the referral happened")


class EvidenceItem(BaseModel):
    question_id: int
    claim: str
    stance: Literal["supports", "challenges", "nuance"]


class Extraction(BaseModel):
    contact_updates: ContactUpdates
    career_tags: list[str] = Field(default_factory=list, description="1-3 short career fields for this person, e.g. 'AI policy'")
    topics: list[str] = Field(default_factory=list, description="what the conversation was about, a few words each")
    open_threads: list[str] = Field(default_factory=list, description="unfinished discussions or questions to pick up next time")
    new_facts: list[NewFact]
    superseded_fact_ids: list[int] = Field(description="ids of existing facts that the new information replaces")
    new_tasks: list[NewTask]
    completed_task_ids: list[int] = Field(description="ids of existing open tasks the recap says are done")
    resources: list[Resource]
    referrals: list[Referral]
    evidence: list[EvidenceItem]
    needs_clarification: list[str] = Field(description="anything ambiguous the user should clarify")


# ---- after-conversation and relationship updates ----
SuggestionKind = Literal["thank_you", "acted_on_advice", "close_loop", "give_back", "reconnect", "other"]


class Suggestion(BaseModel):
    """An AI-suggested next step. Never an obligation; the student can save, dismiss or complete it."""
    kind: SuggestionKind
    with_person: str = Field(description="name of the person this step is with (may be someone other than the contact)")
    title: str = Field(description="short action, verb first")
    why: str = Field(description="the specific reason, grounded in memory")
    priority: int = Field(2, description="1 = most worthwhile, 3 = nice to have")
    timing_label: str = Field("", description="gentle timing, e.g. 'In the next day or two', 'After mid-January', 'Whenever it fits'")
    due_in_days: Optional[int] = Field(None, description="only if there is a natural window; usually null")
    draft: Optional[str] = Field(None, description="short message draft — only for thank_you and close_loop")
    based_on_fact_ids: list[int] = Field(default_factory=list, description="ids of current_facts this suggestion relies on")


class QuestionUpdate(BaseModel):
    question_id: int
    note: str


class RelationshipSummary(BaseModel):
    summary: str = Field(description="where the relationship stands, 3-5 sentences; do not mention task or promise status")
    keep_in_mind: list[str] = Field(description="preferences, boundaries and context that should shape how and when to reach out")


class RelationshipUpdate(RelationshipSummary):
    suggestions: list[Suggestion]
    no_action_needed: bool


class CandidateDecision(BaseModel):
    """E1: one decision per person in `connection_candidates`."""
    name: str
    decision: Literal["suggest", "not_now", "not_relevant"]
    reason: str = Field(description="one sentence; cite the fact that drove the decision")
    suggestion: Optional[Suggestion] = Field(None,
        description="REQUIRED when decision is 'suggest' or 'not_now': the step with this person, timed to respect their constraints")


class ConversationOutcome(RelationshipUpdate):
    candidate_decisions: list[CandidateDecision] = Field(default_factory=list,
        description="E1: exactly one entry per person in connection_candidates")
    replaced_suggestion_ids: list[int] = Field(default_factory=list,
        description="E2: ids from open_suggestions that are now outdated (done, became a promise, or replaced by a new suggestion)")
    understanding: str = Field(description="short paragraph, then 3-5 markdown bullets of key takeaways, incl. what it adds to the student's topics")
    ideas: list[str] = Field(description="career ideas or threads from this conversation worth exploring")
    gaps: list[str] = Field(description="what the student still doesn't know that this person or their network could help with")
    ways_to_continue: list[str] = Field(description="natural topics or angles for the next conversation")
    question_updates: list[QuestionUpdate]

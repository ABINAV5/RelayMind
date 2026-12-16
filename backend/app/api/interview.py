"""Interview endpoints (Interviewer agent). EXPERTS ONLY, each expert only sees their own sessions.

POST /interview/start     -> start (or resume) MY session, optionally on a topic I choose
POST /interview/answer    -> send my answer, get saved facts, contradictions, next question
POST /interview/end       -> close the session, get a summary
GET  /interview/sessions  -> my past and current sessions
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.interviewer import InterviewContext, Interviewer
from app.agents.topics import covered_labels, gap_labels, topic_coverage
from app.api.deps import AnswerText, PersonName, Principal, TeamContext, require_expert
from app.db.database import get_db
from app.db.models import (
    Conflict,
    InterviewSession,
    InterviewTurn,
    KnowledgeGap,
    SessionStatus,
    User,
)
from app.llm.openai_client import LLMError, OpenAIClient
from app.memory.client import MemoryError_, MemoryStore

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/interview", tags=["interview"])
MAX_OPEN_GAPS = 5


# ------------------------------------------------------------------ schemas
class StartRequest(BaseModel):
    expert: PersonName | None = None  # ignored: the expert is the logged-in user
    topic: str | None = None  # optional topic slug (from GET /knowledge/topics) to talk about


class StartResponse(BaseModel):
    session_id: str
    session_number: int
    question: str
    covered_topics: list[str]
    gap_topics: list[str]
    open_gaps: list[str]  # successor questions nobody could answer yet
    resumed: bool  # true if an unfinished session was continued


class AnswerRequest(BaseModel):
    session_id: str
    answer: AnswerText


class ContradictionOut(BaseModel):
    old: str
    new: str
    old_source: str


class AnswerResponse(BaseModel):
    next_question: str
    stored_facts: list[str]
    contradictions: list[ContradictionOut]
    gap_topics: list[str]
    resolved_gaps: list[str]


class EndRequest(BaseModel):
    session_id: str


class EndResponse(BaseModel):
    session_number: int
    facts_stored: int
    summary: str


# ------------------------------------------------------------------ helpers
def build_interviewer(team: TeamContext) -> tuple[Interviewer, MemoryStore]:
    """Wire the Interviewer to the caller's team bank (overridden in tests)."""
    store = MemoryStore(bank_id=team.bank_id)
    return Interviewer(OpenAIClient(), store), store


def _session(db: Session, expert: Principal, session_id: str) -> InterviewSession:
    """Load a session only if it is THIS expert's, in their own organisation (404 otherwise)."""
    s = db.get(InterviewSession, session_id)
    if s is None or s.team_id != expert.team.team_id or s.expert_id != expert.user_id:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    return s


def _open_gaps(db: Session, team: TeamContext) -> list[KnowledgeGap]:
    return list(db.scalars(
        select(KnowledgeGap)
        .where(KnowledgeGap.team_id == team.team_id, KnowledgeGap.resolved.is_(False))
        .order_by(KnowledgeGap.created_at.desc())
        .limit(MAX_OPEN_GAPS)
    ))


def _turns(db: Session, session: InterviewSession) -> list[InterviewTurn]:
    return list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session.id)
                           .order_by(InterviewTurn.turn_number)))


def _context(team: TeamContext, expert: User, session: InterviewSession, coverage: dict[str, int],
             gaps: list[KnowledgeGap], turns: list[InterviewTurn], focus_topic: str | None = None) -> InterviewContext:
    return InterviewContext(
        expert=expert.name, expert_title=expert.job_title, organization=team.organization_name,
        team=team.team_name, session_number=session.session_number, coverage=coverage,
        open_gaps=[g.question for g in gaps],
        history=[(t.question, t.answer) for t in turns if t.answer],
        topics=team.dept.topics, focus_topic=focus_topic,
    )


def _service_error(exc: Exception) -> HTTPException:
    logger.error("interview failed: %s", exc)
    return HTTPException(status_code=503, detail=str(exc))


# ---------------------------------------------------------------- endpoints
@router.post("/start", response_model=StartResponse)
def start_interview(body: StartRequest, principal: Principal = Depends(require_expert),
                    db: Session = Depends(get_db)) -> StartResponse:
    """Start my next session, or resume my unfinished one.

    With ``topic`` the session focuses on that topic (a resumed session's waiting question is
    replaced by one on the chosen topic). Without it, RelayMind picks: open questions from
    successors first, then topics with no knowledge yet.
    """
    team = principal.team
    topics = team.dept.topics
    if body.topic is not None and body.topic not in {t.slug for t in topics}:
        raise HTTPException(status_code=422, detail="Unknown topic. Choose one from GET /knowledge/topics.")
    expert = db.get(User, principal.user_id)
    interviewer, store = build_interviewer(team)
    try:
        coverage = topic_coverage(store.list_facts(), topics)
        gaps = _open_gaps(db, team)

        active = db.scalar(select(InterviewSession).where(
            InterviewSession.expert_id == expert.id, InterviewSession.status == SessionStatus.ACTIVE))
        if active is not None:
            turns = _turns(db, active)
            pending = next((t for t in reversed(turns) if t.answer is None), None)
            if pending is not None and body.topic is None:
                return StartResponse(
                    session_id=active.id, session_number=active.session_number, question=pending.question,
                    covered_topics=covered_labels(coverage, topics), gap_topics=gap_labels(coverage, topics),
                    open_gaps=[g.question for g in gaps], resumed=True,
                )
            if pending is not None:  # expert switched topic: replace the waiting question
                ctx = _context(team, expert, active, coverage, gaps, turns, focus_topic=body.topic)
                highlights = store.recall(f"Most important things {expert.name} explained about {body.topic}")[:6]
                pending.question, pending.topic = interviewer.opening_question(ctx, highlights)
                db.commit()
                return StartResponse(
                    session_id=active.id, session_number=active.session_number, question=pending.question,
                    covered_topics=covered_labels(coverage, topics), gap_topics=gap_labels(coverage, topics),
                    open_gaps=[g.question for g in gaps], resumed=True,
                )
            session = active
        else:
            last = db.scalar(select(func.max(InterviewSession.session_number))
                             .where(InterviewSession.expert_id == expert.id)) or 0
            session = InterviewSession(team_id=team.team_id, expert_id=expert.id, session_number=last + 1)

        ctx = _context(team, expert, session, coverage, gaps, [], focus_topic=body.topic)
        highlights = store.recall(f"Most important things {expert.name} explained")[:6]
        question, topic = interviewer.opening_question(ctx, highlights)
    except (LLMError, MemoryError_) as exc:
        raise _service_error(exc) from exc
    finally:
        store.close()

    db.add(session)
    db.flush()
    db.add(InterviewTurn(session_id=session.id, turn_number=1, question=question, topic=topic))
    db.commit()
    return StartResponse(
        session_id=session.id, session_number=session.session_number, question=question,
        covered_topics=covered_labels(coverage, topics), gap_topics=gap_labels(coverage, topics),
        open_gaps=[g.question for g in gaps], resumed=False,
    )


@router.post("/answer", response_model=AnswerResponse)
def answer_question(body: AnswerRequest, principal: Principal = Depends(require_expert),
                    db: Session = Depends(get_db)) -> AnswerResponse:
    """Process my answer to the waiting question."""
    team = principal.team
    session = _session(db, principal, body.session_id)
    if session.status != SessionStatus.ACTIVE:
        raise HTTPException(status_code=409, detail="This interview session has already ended.")
    turns = _turns(db, session)
    pending = next((t for t in reversed(turns) if t.answer is None), None)
    if pending is None:
        raise HTTPException(status_code=409, detail="No question is waiting for an answer.")
    expert = db.get(User, session.expert_id)

    interviewer, store = build_interviewer(team)
    try:
        coverage = topic_coverage(store.list_facts(), team.dept.topics)
        gaps = _open_gaps(db, team)
        ctx = _context(team, expert, session, coverage, gaps, turns)
        result = interviewer.process_answer(ctx, pending.turn_number, pending.question, body.answer.strip())
    except (LLMError, MemoryError_) as exc:
        raise _service_error(exc) from exc
    finally:
        store.close()

    now = datetime.now(UTC)
    pending.answer, pending.answered_at = body.answer.strip(), now
    pending.topic, pending.entity = result.topic, result.entity
    pending.facts_extracted = len(result.stored_facts)
    session.facts_stored += len(result.stored_facts)
    db.add(InterviewTurn(session_id=session.id, turn_number=pending.turn_number + 1,
                         question=result.next_question, topic=result.next_topic))
    new_source = f"{expert.name} · Session {session.session_number} · {now.date().isoformat()}"
    for c in result.contradictions:
        db.add(Conflict(team_id=team.team_id, old_fact=c.old, old_source=c.old_source, new_fact=c.new,
                        new_source=new_source, resolution="Asked the expert to confirm which is correct"))
    resolved = [gaps[i] for i in result.resolved_gaps]
    for gap in resolved:
        gap.resolved = True
    try:
        db.commit()
    except IntegrityError as exc:
        # Same answer submitted twice at once (double click): the other request won.
        db.rollback()
        raise HTTPException(status_code=409, detail="This answer was already submitted.") from exc

    if result.stored_facts and result.topic in coverage:
        coverage[result.topic] += 1
    return AnswerResponse(
        next_question=result.next_question,
        stored_facts=result.stored_facts,
        contradictions=[ContradictionOut(**vars(c)) for c in result.contradictions],
        gap_topics=gap_labels(coverage, team.dept.topics),
        resolved_gaps=[g.question for g in resolved],
    )


@router.post("/end", response_model=EndResponse)
def end_interview(body: EndRequest, principal: Principal = Depends(require_expert),
                  db: Session = Depends(get_db)) -> EndResponse:
    """Close my session and summarise what was captured."""
    team = principal.team
    session = _session(db, principal, body.session_id)
    turns = _turns(db, session)
    expert = db.get(User, session.expert_id)
    if session.status == SessionStatus.ACTIVE:
        # Drop the unanswered final question so the transcript stays clean.
        for t in turns:
            if t.answer is None:
                db.delete(t)
        session.status, session.ended_at = SessionStatus.ENDED, datetime.now(UTC)

    interviewer, store = build_interviewer(team)
    try:
        ctx = _context(team, expert, session, {}, [], turns)
        summary = interviewer.summarize(ctx)
    except LLMError:
        summary = f"{session.facts_stored} facts were captured in this session."  # summary is optional
    finally:
        store.close()
    db.commit()
    return EndResponse(session_number=session.session_number, facts_stored=session.facts_stored,
                       summary=summary)


class SessionOut(BaseModel):
    session_id: str
    session_number: int
    status: str
    facts_stored: int
    started_at: str
    ended_at: str | None


@router.get("/sessions", response_model=list[SessionOut])
def my_sessions(principal: Principal = Depends(require_expert), db: Session = Depends(get_db)) -> list[SessionOut]:
    """My interview sessions, newest first."""
    rows = db.scalars(select(InterviewSession).where(InterviewSession.expert_id == principal.user_id)
                      .order_by(InterviewSession.session_number.desc())).all()
    return [SessionOut(session_id=s.id, session_number=s.session_number, status=s.status.value,
                       facts_stored=s.facts_stored, started_at=s.started_at.isoformat(),
                       ended_at=s.ended_at.isoformat() if s.ended_at else None) for s in rows]

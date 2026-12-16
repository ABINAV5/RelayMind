"""HTTP boundary and session-local previews for endpoints still in development."""
import json
import os
import re
from collections import Counter
from datetime import date
from pathlib import Path

import requests
import streamlit as st
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "backend" / "data"
config = dotenv_values(ROOT / ".env")
URL = (os.getenv("BACKEND_URL") or config.get("BACKEND_URL") or "http://127.0.0.1:8000").rstrip("/")
MOCK = os.getenv("FRONTEND_MOCK", config.get("FRONTEND_MOCK")) == "1"


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


BANK = read("test_questions.json")
QUESTIONS = BANK["questions"]
SESSIONS = [read(f"interviews/session_{n}.json") for n in range(1, 6)]
# Turn index for each cited session in Q01–Q20, in source order.
TURNS = [[0], [0], [3], [0], [0], [1], [2], [3], [2], [3], [4, 0], [1],
         [0], [2, 2], [3, 0], [4], [], [], [], [2]]


class BackendError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


FIELDS = {
    "/health": "status memory_bank llm memory database",
    "/ask": "answer confidence known sources use_memory",
    "/facts": "stored message fact topic entity conflicts",
    "/interview/start": "session_id session_number question covered_topics gap_topics open_gaps resumed",
    "/interview/answer": "next_question stored_facts contradictions gap_topics resolved_gaps",
    "/interview/end": "session_number facts_stored summary",
    "/knowledge/map": "total_facts sessions topics entities gaps",
}


def is_demo():
    return st.session_state.get("demo", MOCK)


def request(path, body=None):
    try:
        response = requests.request("GET" if body is None else "POST", URL + path,
                                    json=body, timeout=(3, 12 if body is None else 60))
        if response.status_code == 422:
            raise BackendError("Check the length and format of your entry.", 422)
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError
        if not 200 <= response.status_code < 300:
            detail = data.get("detail")
            if detail == "Not Found":
                detail = "RelayMind endpoint missing. Check BACKEND_URL."
            raise BackendError(detail if isinstance(detail, str) else "Backend request failed.",
                               response.status_code)
        fields = FIELDS[path].split()
        if not all(key in data for key in fields):
            raise ValueError
        return data
    except requests.Timeout:
        raise BackendError("The request timed out. Please try again.") from None
    except (requests.RequestException, ValueError):
        raise BackendError("Could not reach RelayMind. Check the server or select demo mode.") from None


@st.cache_data(ttl=30, show_spinner=False)
def live_health(url):
    return request("/health")


def health():
    if st.session_state.get("demo", MOCK):
        return dict(status="ok", memory_bank="accounts-team", llm="ok", memory="ok", database="ok", errors={})
    return live_health(URL)


def preview():
    return st.session_state.setdefault("preview", dict(notes=[], gaps=[], sessions=5, active=None))


def words(text):
    return set(re.findall(r"\w{3,}", text.lower())) - set(
        "the and how who can for what this that when which our should why from with does are".split())


def ask(question, use_memory, asked_by="Anjali", *, demo=None):
    q = question.strip()
    if not 3 <= len(q) <= 1000:
        raise BackendError("Enter 3–1,000 characters.")
    if demo is None:
        demo = st.session_state.get("demo", MOCK)
    if not demo:
        return request("/ask", dict(question=q, use_memory=use_memory, asked_by=asked_by))
    result = dict(use_memory=use_memory, known=True, confidence="low", sources=[])
    if not use_memory:
        if "reject" in q.lower():
            return dict(result, answer="Check the invoice against the purchase order, verify tax details and look for duplicate invoice numbers. Ask the vendor to correct any discrepancies.")
        return dict(result, answer="Review the relevant documents and confirm the procedure with your accounts lead. I don’t have access to your company’s records.")
    for note in reversed(preview()["notes"]):
        if len(words(q) & words(note["excerpt"])) >= 2:
            return dict(result, answer=note["excerpt"], sources=[note], confidence="medium")
    for i, item in enumerate(QUESTIONS):
        if q.lower().rstrip("?.") != item["question"].lower().rstrip("?."):
            continue
        if not item["source_sessions"]:
            break
        for n, index in zip(item["source_sessions"], TURNS[i], strict=True):
            s = SESSIONS[n-1]
            result["sources"].append(dict(person=s["expert"], session=n, date=s["date"],
                                          excerpt=s["turns"][index]["answer"]))
        return dict(result, answer=item["expected_answer"], confidence="high")
    gaps = preview()["gaps"]
    if not any(g["question"] == q for g in gaps):
        gaps.append(dict(question=q, asked_by=asked_by, date=date.today().isoformat()))
    return dict(result, known=False, answer="I don’t know.")


def save(text, person, session=None):
    if not text.strip():
        raise BackendError("Please enter a note.")
    conflicts = []
    for item, pattern, value in zip(BANK["contradictions"], ["ageing", "approval"], ["7", "10"]):
        if pattern in text.lower() and re.search(r"\d", text) and not re.search(rf"\b{value}(?!\d)", text):
            conflicts.append(dict(old=item["new"]["statement"], old_source="Suresh · Session 5",
                                  resolution="New note takes priority in this preview. History retained."))
    preview()["notes"].append(dict(person=person, session=session, date=date.today().isoformat(), excerpt=text.strip()))
    return conflicts


def add_fact(text, added_by="Anjali"):
    text = text.strip()
    if not 5 <= len(text) <= 2000:
        raise BackendError("Enter a fact between 5 and 2,000 characters.")
    if not is_demo():
        return request("/facts", dict(text=text, added_by=added_by))
    if text.endswith("?") or text.lower() in {"hello", "hello!", "good morning"}:
        return dict(stored=False, message="Enter a statement about your team’s work.",
                    fact=None, entity=None, topic=None, conflicts=[])
    return dict(stored=True, message="Saved in this demo.", fact=text, topic="New notes",
                entity=None, conflicts=save(text, added_by))


TOPICS = ["Ageing report", "Approval limits", "Payment exceptions"]
PROMPTS = ["When do you send the vendor ageing report to the CFO?",
           "What invoice amount needs CFO approval?",
           "How do you handle an urgent payment outside the usual run?",
           "What else should Anjali know before taking over?"]


def start_interview(expert):
    if not is_demo():
        return request("/interview/start", dict(expert=expert))
    p = preview()
    n = p["sessions"] + 1
    p["active"] = dict(id=f"demo-{n}", expert=expert, count=0)
    return dict(session_id=p["active"]["id"], session_number=n, question=PROMPTS[0],
                covered_topics=["Vendor checks", "GST"], gap_topics=TOPICS, resumed=False,
                open_gaps=[g["question"] for g in p["gaps"]])


def active(session_id):
    a = preview()["active"]
    if not a or a["id"] != session_id:
        raise BackendError("This session has ended.")
    return a


def send_answer(session_id, answer):
    answer = answer.strip()
    if not 1 <= len(answer) <= 4000:
        raise BackendError("Enter an answer of up to 4,000 characters.")
    if not is_demo():
        return request("/interview/answer", dict(session_id=session_id, answer=answer))
    a = active(session_id)
    issues = save(answer, a["expert"], preview()["sessions"] + 1)
    a["count"] += 1
    prompt = PROMPTS[min(a["count"], 3)]
    if issues:
        prompt = "This differs from session 5. Which version should Anjali follow? " + prompt
    return dict(next_question=prompt, stored_facts=[answer],
                contradictions=[dict(old=c["old"], old_source=c["old_source"], new=answer) for c in issues],
                gap_topics=TOPICS[a["count"]:], resolved_gaps=[])


def end_interview(session_id):
    if not is_demo():
        return request("/interview/end", dict(session_id=session_id))
    a = active(session_id)
    p = preview()
    p["active"] = None
    p["sessions"] += 1
    return dict(session_number=p["sessions"], facts_stored=a["count"],
                summary=f"Session {p['sessions']} complete. {a['count']} notes captured in this demo.")


def kind(name):
    if name in ("CFO", "Ramesh Iyer", "Anjali", "Suresh"):
        return "person"
    if name.startswith(("SAP", "HDFC", "GSTR", "E-invoicing")):
        return "system"
    if name.startswith(("Lakshmi", "Reddy", "Bharat", "Sri ", "Godavari")):
        return "vendor"
    return "process"


def get_knowledge_map():
    if not is_demo():
        return request("/knowledge/map")
    p = preview()
    pairs = [(s["title"], t["entity"]) for s in SESSIONS for t in s["turns"]]
    pairs.extend(("New notes", n["person"]) for n in p["notes"])
    counts = Counter(e for _, e in pairs)
    topics = [dict(topic=t, fact_count=count, entities=sorted({e for title, e in pairs if title == t}))
              for t, count in Counter(t for t, _ in pairs).most_common()]
    return dict(total_facts=len(pairs), sessions=p["sessions"], topics=topics,
                entities=[dict(name=e, type=kind(e), fact_count=c) for e, c in counts.most_common()],
                gaps=p["gaps"])

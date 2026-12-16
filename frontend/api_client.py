"""RelayMind v2. Tokens are scoped to one Streamlit session."""
import os
from pathlib import Path
from time import monotonic
from urllib.parse import quote

import requests
import streamlit as st
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
URL = (os.getenv("BACKEND_URL") or dotenv_values(ROOT / ".env").get("BACKEND_URL")
       or "http://127.0.0.1:8000").rstrip("/")
state = st.session_state


class BackendError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def offline():
    return state.get("auth", {}).get("offline", False)


def request(path, body=None, *, method=None, public=False, token=None):
    headers = {}
    if not public:
        token = token or state.get("auth", {}).get("access_token")
        if not token:
            raise BackendError("Please log in again.", 401)
        headers["Authorization"] = "Bearer " + token
    try:
        response = requests.request(method or ("GET" if body is None else "POST"), URL + path,
                                    json=body, headers=headers, allow_redirects=False,
                                    timeout=(3, 8 if path == "/health" else 60))
        if response.status_code == 204:
            return None
        data = response.json()
    except requests.Timeout:
        raise BackendError("Request timed out. Check whether it completed before retrying.") from None
    except (requests.RequestException, ValueError):
        raise BackendError("Cannot reach the RelayMind API. Check the server address and connection.") from None
    if not 200 <= response.status_code < 300:
        detail = data.get("detail") if isinstance(data, dict) else None
        if isinstance(detail, list):
            detail = " ".join(str(x.get("msg", "")) for x in detail)
        if response.status_code == 429:
            detail = "Too many attempts. Please wait 15 minutes."
        if not public and response.status_code == 401 and detail != "Your current password is incorrect.":
            raise BackendError("Please log in again.", 401)
        raise BackendError(detail or "Request failed. Please try again.", response.status_code)
    return data


def cached(path, seconds=30):
    cache = state.setdefault("responses", {})
    if path not in cache or monotonic() - cache[path][0] > seconds:
        data = request(path, public=path == "/health")
        cache[path] = (monotonic(), data)
    return cache[path][1]


def refresh():
    state.pop("responses", None)


def health():
    return cached("/health")


def departments():
    return request("/auth/departments", public=True)


def login(email, password):
    return request("/auth/login", dict(email=email.strip(), password=password), public=True)


def transcribe(audio, mime="audio/wav", language="auto"):
    """Send a voice recording to the server; returns the recognised text."""
    token = state.get("auth", {}).get("access_token")
    if not token:
        raise BackendError("Please log in again.", 401)
    ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a"}.get(mime, "wav")
    try:
        response = requests.post(URL + "/transcribe", headers={"Authorization": "Bearer " + token},
                                 files={"audio": (f"speech.{ext}", audio, mime)},
                                 data={"language": language or "auto"}, timeout=(3, 90))
        data = response.json()
    except requests.Timeout:
        raise BackendError("Transcription timed out. Please try a shorter recording.") from None
    except (requests.RequestException, ValueError):
        raise BackendError("Cannot reach the RelayMind API. Check the server address and connection.") from None
    if response.status_code == 401:
        raise BackendError("Please log in again.", 401)
    if not 200 <= response.status_code < 300:
        detail = data.get("detail") if isinstance(data, dict) else None
        raise BackendError(detail if isinstance(detail, str) else "Transcription failed.", response.status_code)
    return data.get("text", "")


def activate(email, password):
    return request("/auth/activate", dict(email=email.strip(), password=password), public=True)


def register(**data):
    return request("/auth/register", data, public=True)


def demo_login(role, local=False):
    if not local:
        return request("/auth/demo-login", dict(role=role), public=True)
    name = {"admin": "Admin", "expert": "Suresh", "successor": "Anjali"}[role]
    return dict(offline=True, user=dict(id=role, role=role, name=name, must_change_password=False),
                organization=dict(name="Deccan Pharma", is_demo=True),
                department=dict(label="Accounts Payable"))


def me():
    return request("/auth/me")


def change_password(current, new):
    return request("/auth/change-password", dict(current_password=current, new_password=new))


def org():
    if offline():
        return dict(name="Deccan Pharma", description="Accounts payable handover",
                    members=dict(admin=1, expert=1, successor=1), interview_sessions=get_knowledge_map()["sessions"])
    return request("/org")


def update_org(name, description):
    return request("/org", dict(name=name, description=description), method="PATCH")


def members():
    if offline():
        return [dict(**demo_login(r, True)["user"], is_active=True, email="Sample account",
                     last_login_at=None, job_title=None) for r in ("admin", "expert", "successor")]
    return request("/org/members")


def add_member(**data):
    return request("/org/members", data)


def reset_member_password(uid):
    return request(f"/org/members/{quote(uid, safe='')}/reset-password", {})


def update_member(uid, **data):
    return request(f"/org/members/{quote(uid, safe='')}", data, method="PATCH")


def topics():
    if offline():
        import sample_data as sample
        return dict(topics=[dict(slug=t, label=t, hint=q, fact_count=0)
                            for t, q in zip(sample.TOPICS, sample.PROMPTS)])
    return cached("/knowledge/topics")


def suggestions():
    if offline():
        import sample_data as sample
        return dict(suggestions=sample.QUESTIONS, message="")
    return cached("/knowledge/suggestions?limit=6")


def my_sessions():
    if offline():
        import sample_data as sample
        rows = [dict(session_number=s["session"], status="ended", facts_stored=len(s["turns"]),
                     started_at=s["date"], ended_at=s["date"]) for s in sample.SESSIONS]
        return rows + sample.preview().get("completed", [])
    return request("/interview/sessions")


def start_interview(topic=None):
    if offline():
        import sample_data as sample
        return sample.start_interview("Suresh", topic)
    return request("/interview/start", dict(topic=topic))


def send_answer(session_id, answer):
    refresh()
    if offline():
        import sample_data as sample
        return sample.send_answer(session_id, answer)
    return request("/interview/answer", dict(session_id=session_id, answer=answer.strip()))


def end_interview(session_id):
    refresh()
    if offline():
        import sample_data as sample
        result = sample.end_interview(session_id)
        sample.preview().setdefault("completed", []).append(dict(session_number=result["session_number"],
            facts_stored=result["facts_stored"], status="ended", started_at="Demo", ended_at="Demo"))
        return result
    return request("/interview/end", dict(session_id=session_id))


def ask(question, use_memory, *, token=None):
    if token is None and offline():
        import sample_data as sample
        return sample.ask(question, use_memory, state.auth["user"]["name"])
    return request("/ask", dict(question=question.strip(), use_memory=use_memory), token=token)


def add_fact(text):
    refresh()
    if offline():
        import sample_data as sample
        return sample.add_fact(text, state.auth["user"]["name"])
    return request("/facts", dict(text=text.strip()))


def get_knowledge_map():
    if offline():
        import sample_data as sample
        return sample.get_knowledge_map()
    return cached("/knowledge/map")

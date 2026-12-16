"""Security tests: registration, login, roles and ORGANISATION ISOLATION (no network)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agents.answerer import Answerer
from app.agents.interviewer import Interviewer
from app.api import ask as ask_api
from app.api import auth as auth_api
from app.api import interview as interview_api
from app.api import knowledge as knowledge_api
from app.config import get_settings
from app.db.database import SessionLocal
from app.db.models import KnowledgeGap, Organization, Team
from app.main import app
from app.security import hash_password, login_limiter, password_problem, verify_password

PASSWORD = "Secure123pass"


class Mem:
    """Fake memory that records which bank it was opened for."""

    banks: list[str] = []

    def __init__(self, bank_id: str) -> None:
        self.bank_id = bank_id
        Mem.banks.append(bank_id)

    def recall(self, query):
        return []

    def list_facts(self):
        return []

    def store_fact(self, *a, **k):
        pass

    def close(self):
        pass


class LLM:
    def __init__(self, *responses):
        self.responses = list(responses)

    def generate(self, prompt, *a, **k):
        if "in_scope" in prompt:
            return '{"in_scope": true}'
        return self.responses.pop(0) if self.responses else json.dumps(
            {"question": "Welcome! What do you do first each day?", "topic": "other"})


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DEMO_ANONYMOUS", "false")
    get_settings.cache_clear()
    monkeypatch.setattr(auth_api, "create_org_bank", lambda *a, **k: None)
    monkeypatch.setattr(ask_api, "build_answerer",
                        lambda team: (Answerer(LLM(), Mem(team.bank_id), team.team_name, ""), Mem(team.bank_id)))
    monkeypatch.setattr(interview_api, "build_interviewer",
                        lambda team: (Interviewer(LLM(), Mem(team.bank_id)), Mem(team.bank_id)))
    monkeypatch.setattr(knowledge_api, "load_facts", lambda team: Mem(team.bank_id).list_facts())
    monkeypatch.setattr(knowledge_api, "entity_llm", lambda: None)
    Mem.banks = []
    login_limiter._failures.clear()
    with TestClient(app) as c:
        yield c


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register(c: TestClient, org: str, email: str, dept: str = "it-support") -> dict:
    r = c.post("/auth/register", json={"organization_name": org, "department": dept, "admin_name": "Admin " + org,
                                       "email": email, "password": PASSWORD})
    assert r.status_code == 201, r.text
    return r.json()


def add_member(c: TestClient, admin_token: str, name: str, email: str, role: str) -> tuple[dict, str]:
    """Admin invites by email (no password); the member sets their own password via /auth/activate."""
    r = c.post("/org/members", headers=auth(admin_token), json={"name": name, "email": email, "role": role})
    assert r.status_code == 201, r.text
    body = r.json()
    assert "temporary_password" not in body and body["member"]["status"] == "invited"
    activated = c.post("/auth/activate", json={"email": email, "password": PASSWORD})
    assert activated.status_code == 200, activated.text
    return activated.json(), PASSWORD


@pytest.fixture
def two_orgs(client):
    """Org A (IT support) and org B (clinic), each with an admin, an expert and a successor."""
    out = {}
    for key, dept in (("a", "it-support"), ("b", "clinic-front-desk")):
        admin = register(client, f"Org {key.upper()}", f"admin@{key}.com", dept)
        expert, _ = add_member(client, admin["access_token"], f"Expert {key}", f"expert@{key}.com", "expert")
        succ, _ = add_member(client, admin["access_token"], f"Successor {key}", f"succ@{key}.com", "successor")
        out[key] = {"admin": admin, "expert": expert, "successor": succ}
    return out


# ------------------------------------------------------------- passwords
def test_password_hashing() -> None:
    stored = hash_password(PASSWORD)
    assert stored.startswith("scrypt$") and PASSWORD not in stored
    assert verify_password(PASSWORD, stored) and not verify_password("wrong123", stored)
    assert hash_password(PASSWORD) != stored  # random salt
    assert not verify_password(PASSWORD, None)
    assert password_problem("short1")  # under 8 characters
    for flexible in ("lettersonly", "12345678", "my secret phrase", "पासवर्ड१२३४५"):
        assert password_problem(flexible) is None
    assert password_problem(PASSWORD) is None


# ---------------------------------------------------------- registration
def test_register_creates_org_admin_and_private_bank(client) -> None:
    body = register(client, "Sunrise Hospitals", "Owner@Sunrise.com", "clinic-front-desk")
    assert body["user"]["role"] == "admin" and body["user"]["email"] == "owner@sunrise.com"
    assert body["organization"]["is_demo"] is False
    assert body["department"]["label"] == "Clinic / Hospital Front Desk"
    with SessionLocal() as db:
        team = db.scalar(select(Team).join(Organization).where(Organization.name == "Sunrise Hospitals"))
        assert team.hindsight_bank_id.startswith("org-") and team.hindsight_bank_id != "test-bank"
    me = client.get("/auth/me", headers=auth(body["access_token"])).json()
    assert me["organization"]["name"] == "Sunrise Hospitals"


@pytest.mark.parametrize("change, status", [
    ({"email": "not-an-email"}, 422),
    ({"password": "weak"}, 422),
    ({"department": "astronauts"}, 422),
    ({"organization_name": " "}, 422),
])
def test_register_validation(client, change, status) -> None:
    body = {"organization_name": "X Ltd", "department": "it-support", "admin_name": "Ann",
            "email": "ann@x.com", "password": PASSWORD, **change}
    assert client.post("/auth/register", json=body).status_code == status


def test_register_duplicate_email(client) -> None:
    register(client, "One", "same@x.com")
    r = client.post("/auth/register", json={"organization_name": "Two", "department": "it-support",
                                            "admin_name": "Bo", "email": "SAME@x.com", "password": PASSWORD})
    assert r.status_code == 409


def test_departments_list_is_public() -> None:
    with TestClient(app) as c:
        deps = c.get("/auth/departments").json()
    assert len(deps) >= 20 and {"slug", "label", "category", "topics"} <= deps[0].keys()


# ----------------------------------------------------------------- login
def test_login_and_generic_errors(client) -> None:
    register(client, "Acme", "a@acme.com")
    assert client.post("/auth/login", json={"email": "A@ACME.com", "password": PASSWORD}).status_code == 200
    wrong = client.post("/auth/login", json={"email": "a@acme.com", "password": "nope12345"})
    unknown = client.post("/auth/login", json={"email": "ghost@acme.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Invalid email or password."}


def test_login_rate_limited(client) -> None:
    register(client, "Acme", "a@acme.com")
    for _ in range(8):
        client.post("/auth/login", json={"email": "a@acme.com", "password": "bad-guess1"})
    r = client.post("/auth/login", json={"email": "a@acme.com", "password": PASSWORD})
    assert r.status_code == 429


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer garbage"}, {"Authorization": "Basic abc"}])
def test_protected_endpoints_need_a_valid_token(client, headers) -> None:
    for method, path in [("get", "/auth/me"), ("post", "/ask"), ("get", "/knowledge/map"),
                         ("post", "/interview/start"), ("get", "/org/members")]:
        extra = {"json": {"question": "hello?"}} if method == "post" else {}
        r = getattr(client, method)(path, headers=headers, **extra)
        assert r.status_code == 401, (path, r.status_code)


def test_expired_token_rejected(client) -> None:
    body = register(client, "Acme", "a@acme.com")
    expired = jwt.encode({"sub": body["user"]["id"], "typ": "access", "exp": datetime.now(UTC) - timedelta(1)},
                         get_settings().jwt_secret, algorithm="HS256")
    r = client.get("/auth/me", headers=auth(expired))
    assert r.status_code == 401 and "expired" in r.json()["detail"]


def test_token_signed_with_another_secret_rejected(client) -> None:
    body = register(client, "Acme", "a@acme.com")
    forged = jwt.encode({"sub": body["user"]["id"], "typ": "access", "exp": datetime.now(UTC) + timedelta(1)},
                        "attacker-secret-attacker-secret-attacker", algorithm="HS256")
    assert client.get("/auth/me", headers=auth(forged)).status_code == 401


# ------------------------------------------------------- members & roles
def test_invite_then_member_sets_own_password(client) -> None:
    admin = register(client, "Acme", "a@acme.com")
    tok = auth(admin["access_token"])
    invited = client.post("/org/members", headers=tok,
                          json={"name": "Ravi", "email": "Ravi@Acme.com", "role": "expert"}).json()
    assert invited["member"]["status"] == "invited" and "Set up your account" in invited["message"]
    # Can't log in before setting a password; the message explains what to do.
    r = client.post("/auth/login", json={"email": "ravi@acme.com", "password": "anything1"})
    assert r.status_code == 401 and "Set up your account" in r.json()["detail"]
    # Weak password rejected, then set up works (email is case-insensitive).
    assert client.post("/auth/activate", json={"email": "ravi@acme.com", "password": "weak"}).status_code == 422
    done = client.post("/auth/activate", json={"email": "RAVI@acme.com", "password": "NewPass123"})
    assert done.status_code == 200 and done.json()["user"]["must_change_password"] is False
    # Can't be claimed a second time; normal login now works.
    assert client.post("/auth/activate", json={"email": "ravi@acme.com", "password": "Other1234"}).status_code == 409
    assert client.post("/auth/login", json={"email": "ravi@acme.com", "password": "NewPass123"}).status_code == 200
    members = {m["email"]: m["status"] for m in client.get("/org/members", headers=tok).json()}
    assert members["ravi@acme.com"] == "active"


def test_activate_only_for_invited_emails(client) -> None:
    register(client, "Acme", "a@acme.com")
    assert client.post("/auth/activate", json={"email": "stranger@acme.com", "password": PASSWORD}).status_code == 404
    assert client.post("/auth/activate", json={"email": "a@acme.com", "password": PASSWORD}).status_code == 409
    demo = client.post("/auth/activate", json={"email": "suresh@demo.relaymind.app", "password": PASSWORD})
    assert demo.status_code == 404  # demo accounts can never get a password


def test_reset_password_returns_member_to_invited(client, two_orgs) -> None:
    a = two_orgs["a"]
    uid = a["expert"]["user"]["id"]
    r = client.post(f"/org/members/{uid}/reset-password", headers=auth(a["admin"]["access_token"]))
    assert r.status_code == 200 and r.json()["member"]["status"] == "invited" and "temporary_password" not in r.json()
    assert client.post("/auth/login", json={"email": "expert@a.com", "password": PASSWORD}).status_code == 401
    assert client.post("/auth/activate", json={"email": "expert@a.com", "password": "Fresh12345"}).status_code == 200


def test_deactivated_invite_cannot_be_set_up(client, two_orgs) -> None:
    a = two_orgs["a"]
    tok = auth(a["admin"]["access_token"])
    uid = client.post("/org/members", headers=tok,
                      json={"name": "Temp", "email": "temp@a.com", "role": "successor"}).json()["member"]["id"]
    client.patch(f"/org/members/{uid}", headers=tok, json={"is_active": False})
    assert client.post("/auth/activate", json={"email": "temp@a.com", "password": PASSWORD}).status_code == 404


def test_roles_are_enforced(client, two_orgs) -> None:
    a = two_orgs["a"]
    assert client.post("/interview/start", headers=auth(a["successor"]["access_token"]), json={}).status_code == 403
    assert client.post("/interview/start", headers=auth(a["admin"]["access_token"]), json={}).status_code == 403
    assert client.get("/org/members", headers=auth(a["expert"]["access_token"])).status_code == 403
    assert client.post("/org/members", headers=auth(a["successor"]["access_token"]),
                       json={"name": "Xavier", "email": "x@a.com", "role": "admin"}).status_code == 403
    assert client.post("/interview/start", headers=auth(a["expert"]["access_token"]), json={}).status_code == 200


def test_deactivated_member_is_locked_out_immediately(client, two_orgs) -> None:
    a = two_orgs["a"]
    tok = a["expert"]["access_token"]
    assert client.get("/auth/me", headers=auth(tok)).status_code == 200
    r = client.patch(f"/org/members/{a['expert']['user']['id']}", headers=auth(a["admin"]["access_token"]),
                     json={"is_active": False})
    assert r.status_code == 200
    assert client.get("/auth/me", headers=auth(tok)).status_code == 401  # existing token stops working
    assert client.post("/auth/login", json={"email": "expert@a.com", "password": "x"}).status_code == 401


def test_admin_cannot_lock_themselves_out(client, two_orgs) -> None:
    a = two_orgs["a"]
    r = client.patch(f"/org/members/{a['admin']['user']['id']}", headers=auth(a["admin"]["access_token"]),
                     json={"is_active": False})
    assert r.status_code == 400


# -------------------------------------------------- ORGANISATION ISOLATION
def test_admin_sees_and_manages_only_own_members(client, two_orgs) -> None:
    a, b = two_orgs["a"], two_orgs["b"]
    emails = {m["email"] for m in client.get("/org/members", headers=auth(a["admin"]["access_token"])).json()}
    assert emails == {"admin@a.com", "expert@a.com", "succ@a.com"}
    b_expert = b["expert"]["user"]["id"]
    tok_a = auth(a["admin"]["access_token"])
    assert client.patch(f"/org/members/{b_expert}", headers=tok_a, json={"is_active": False}).status_code == 404
    assert client.post(f"/org/members/{b_expert}/reset-password", headers=tok_a).status_code == 404


def test_each_org_uses_only_its_own_memory_bank(client, two_orgs) -> None:
    a, b = two_orgs["a"], two_orgs["b"]
    with SessionLocal() as db:
        banks = {t.organization.name: t.hindsight_bank_id for t in db.scalars(select(Team))}
    Mem.banks = []
    client.post("/ask", headers=auth(a["successor"]["access_token"]), json={"question": "How do I reset VPN?"})
    client.get("/knowledge/map", headers=auth(b["successor"]["access_token"]))
    assert Mem.banks and set(Mem.banks) == {banks["Org A"], banks["Org B"]}
    assert Mem.banks[0] == banks["Org A"] and Mem.banks[-1] == banks["Org B"]


def test_knowledge_gaps_never_leak_across_orgs(client, two_orgs) -> None:
    a, b = two_orgs["a"], two_orgs["b"]
    client.post("/ask", headers=auth(a["successor"]["access_token"]), json={"question": "Secret A process?"})
    gaps_b = client.get("/knowledge/map", headers=auth(b["admin"]["access_token"])).json()["gaps"]
    gaps_a = client.get("/knowledge/map", headers=auth(a["admin"]["access_token"])).json()["gaps"]
    assert [g["question"] for g in gaps_a] == ["Secret A process?"] and gaps_b == []
    with SessionLocal() as db:
        assert db.scalar(select(KnowledgeGap)).asked_by_id == a["successor"]["user"]["id"]


def test_expert_cannot_touch_another_orgs_or_colleagues_session(client, two_orgs) -> None:
    a, b = two_orgs["a"], two_orgs["b"]
    sid = client.post("/interview/start", headers=auth(a["expert"]["access_token"]), json={}).json()["session_id"]
    for other in (b["expert"]["access_token"],):
        assert client.post("/interview/answer", headers=auth(other),
                           json={"session_id": sid, "answer": "hijack"}).status_code == 404
        assert client.post("/interview/end", headers=auth(other), json={"session_id": sid}).status_code == 404
    # A second expert in the SAME org can't use it either.
    second, _ = add_member(client, a["admin"]["access_token"], "Expert two", "expert2@a.com", "expert")
    assert client.post("/interview/end", headers=auth(second["access_token"]),
                       json={"session_id": sid}).status_code == 404


def test_department_topics_follow_the_org(client, two_orgs) -> None:
    topics_a = client.get("/knowledge/topics", headers=auth(two_orgs["a"]["expert"]["access_token"])).json()
    topics_b = client.get("/knowledge/topics", headers=auth(two_orgs["b"]["expert"]["access_token"])).json()
    assert topics_a["department"] == "IT Support & Helpdesk"
    assert topics_b["department"] == "Clinic / Hospital Front Desk"
    assert {t["slug"] for t in topics_a["topics"]} != {t["slug"] for t in topics_b["topics"]}


# ------------------------------------------------------------------- demo
def test_demo_login_reaches_only_the_demo_org(client) -> None:
    for role in ("admin", "expert", "successor"):
        body = client.post("/auth/demo-login", json={"role": role}).json()
        assert body["organization"]["is_demo"] is True and body["user"]["role"] == role
    demo_admin = client.post("/auth/demo-login", json={"role": "admin"}).json()["access_token"]
    new = {"name": "Xavier", "email": "x@x.com", "role": "expert"}
    r = client.post("/org/members", headers=auth(demo_admin), json=new)
    assert r.status_code == 403  # the public demo can't be changed
    assert client.post("/auth/demo-login", json={"role": "owner"}).status_code == 422


def test_demo_accounts_have_no_password(client) -> None:
    r = client.post("/auth/login", json={"email": "suresh@demo.relaymind.app", "password": ""})
    assert r.status_code == 401


def test_demo_can_be_switched_off(client, monkeypatch) -> None:
    monkeypatch.setenv("DEMO_ENABLED", "false")
    get_settings.cache_clear()
    assert client.post("/auth/demo-login", json={"role": "expert"}).status_code == 404

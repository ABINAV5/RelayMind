"""Offline UI and V2 HTTP contract tests. No remote services needed."""
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import api_client as api


def click(app, label):
    return next(b for b in app.button if label in b.label).click().run()


class Frontend(unittest.TestCase):
    def setUp(self):
        # AppTest has no JavaScript runtime or browser microphone.
        self.enterContext(patch("components.mic_input.mic_text", return_value=None))

    def page(self, name="app", role=None, live=False):
        a = AppTest.from_file(name+".py", default_timeout=15)
        if role:
            auth = api.demo_login(role, True)
            if live:
                auth.update(offline=False, access_token="test-token")
                auth["organization"]["is_demo"] = False
            a.session_state["auth"] = auth
        a.run()
        self.assertFalse(a.exception)
        return a

    @patch("api_client.health", return_value={"status":"ok"})
    def test_routes(self, _):
        for role in (None, "expert", "successor", "admin"):
            a = self.page(role=role)
            keys = a.session_state["routes"]
            self.assertEqual("members" in keys, role == "admin")
            self.assertEqual("expert" in keys, role == "expert")
            if role:
                a.session_state["secret_note"] = "private"
                click(a, "Log out")
                self.assertNotIn("secret_note", a.session_state)
                self.assertNotIn("auth", a.session_state)

    @patch("api_client.health", return_value={"status":"ok"})
    def test_forced_password(self, _):
        a = AppTest.from_file("app.py")
        auth = api.demo_login("admin", True)
        auth["user"].update(must_change_password=True, email="sample@example.org")
        a.session_state["auth"] = auth
        a.run()
        self.assertFalse(a.exception)
        self.assertEqual(list(a.session_state["routes"]), ["password"])

    def test_compare(self):
        a = self.page("pages/successor_home","successor")
        a.toggle(key="compare").set_value(True).run()
        click(a,"Lakshmi")
        self.assertFalse(a.exception)
        results = a.session_state["demo_history"][0][2]
        self.assertEqual(results[True]["sources"][0]["session"], 4)
        self.assertFalse(results[False]["sources"])
        a.text_area(key="question").set_value("An unknown procedure")
        click(a,"Ask RelayMind")
        self.assertTrue(a.session_state["preview"]["gaps"])

    def test_interview(self):
        a = self.page("pages/expert_home","expert")
        click(a,"Start or resume")
        a.text_area(key="answer").set_value("The ageing report is due on the 5th.")
        click(a,"Send answer")
        self.assertTrue(a.warning)
        click(a,"End session")
        self.assertTrue(a.success)
        self.assertFalse(a.exception)

    @patch("api_client.requests.request")
    def test_token(self, http):
        http.return_value.status_code = 200
        http.return_value.json.return_value = {"answer":"ok"}
        api.ask("Example", True, token="abc")
        self.assertEqual(http.call_args.kwargs["headers"]["Authorization"], "Bearer abc")
        self.assertEqual(http.call_args.kwargs["json"], dict(question="Example", use_memory=True))
        http.return_value.status_code = 401
        with self.assertRaisesRegex(api.BackendError, "log in again"):
            api.ask("Example", True, token="expired")

    @patch("api_client.requests.request")
    def test_live_resume(self, http):
        http.return_value.status_code = 200
        def reply(method,url,**kw):
            self.assertEqual(kw["headers"]["Authorization"], "Bearer test-token")
            response = http.return_value
            if url.endswith("/topics"):
                data = dict(topics=[])
            elif url.endswith("/start"):
                self.assertEqual(kw["json"],dict(topic=None))
                data = dict(session_id="id", session_number=6, resumed=True, open_gaps=["Due date?"],
                            covered_topics=[], gap_topics=[], question="When?")
            elif url.endswith("/answer"):
                data = dict(contradictions=[], stored_facts=["Monday"], next_question="Why?",
                            resolved_gaps=["Due date?"], gap_topics=[])
            else:
                data = dict(summary="Done",facts_stored=1)
            response.json.return_value = data
            return response
        http.side_effect = reply
        a = self.page("pages/expert_home","expert",True)
        click(a,"Start or resume")
        a.text_area(key="answer").set_value("Monday")
        click(a,"Send answer")
        self.assertTrue(a.success)
        click(a,"End session")
        self.assertFalse(a.exception)

    @patch("api_client.suggestions", return_value={"suggestions":[]})
    @patch("api_client.requests.request")
    def test_update(self, http, _):
        a = self.page("pages/successor_home","expert",True)
        text = "The report is due Monday."
        a.text_area(key="update").set_value(text)
        http.return_value.status_code = 503
        http.return_value.json.return_value = {"detail":"Try again"}
        click(a,"Save to memory")
        self.assertTrue(a.error)
        self.assertEqual(a.text_area(key="update").value, text)
        http.return_value.status_code = 200
        http.return_value.json.return_value = dict(stored=True, message="Saved", facts=[text],
            conflicts=[dict(old="Tuesday",old_source="R",resolution="Updated")])
        click(a,"Save to memory")
        self.assertEqual(http.call_args.kwargs["json"], {"text":text})
        self.assertTrue(a.warning)
        self.assertTrue(a.success)

    def test_demo_entry(self):
        a = self.page("pages/demo")
        self.assertEqual(len(a.button), 3)

    @patch("api_client.departments",return_value=[dict(category="Tech", label="IT", slug="it",
           description="Systems", topics=["Access"])])
    @patch("components.ui.link")
    def test_registration(self, *_):
        a = self.page("pages/register")
        self.assertEqual(a.selectbox[1].value["slug"], "it")

    @patch("api_client.health", return_value={"status":"ok"})
    @patch("api_client.login")
    def test_login_and_expiry(self, login, _):
        auth = api.demo_login("expert", True)
        auth.update(offline=False, access_token="token")
        login.return_value = auth
        a = self.page()
        a.text_input[0].set_value("sample@example.org")
        a.text_input[1].set_value("example1")
        with patch("api_client.get_knowledge_map", side_effect=api.BackendError("Expired",401)):
            click(a, "Log in")
        self.assertFalse(a.exception)
        login.assert_called_once()
        self.assertNotIn("auth", a.session_state)
        self.assertIn("login", a.session_state["routes"])

    @patch("api_client.members", return_value=[])
    @patch("api_client.add_member")
    def test_member_creation(self, add, _):
        add.return_value = dict(member={"name":"Maya"}, message="Maya can now open RelayMind and set up her account.")
        a = self.page("pages/admin_members","admin",True)
        a.text_input[0].set_value("Maya")
        a.text_input[1].set_value("maya@example.org")
        click(a, "Invite member")
        self.assertIn("set up her account", a.success[0].value)
        self.assertFalse(a.code)  # no password is ever shown
        add.assert_called_once()

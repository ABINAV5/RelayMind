"""Run with python -m unittest from frontend/."""
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
import api_client as api


class Frontend(TestCase):
    def setUp(self):
        with patch.object(api, "MOCK", True):
            self.app = AppTest.from_file("app.py", default_timeout=20).run()
        self.assertFalse(self.app.exception)

    def page(self, path, demo=True):
        a = AppTest.from_file("pages/" + path + ".py", default_timeout=20)
        a.session_state["demo"] = demo
        a.session_state["role"] = "Anjali"
        a.session_state["offline"] = False
        if "preview" in self.app.session_state:
            a.session_state["preview"] = self.app.session_state["preview"]
        self.app = a.run()
        self.assertFalse(a.exception)
        return a

    def test_compare_and_gap(self):
        a = self.page("2_Ask")
        a.toggle(key="compare").set_value(True).run()
        next(b for b in a.button if "Lakshmi" in b.label).click().run()
        self.assertFalse(a.exception)
        self.assertEqual(a.session_state["demo_history"][0][2][True]["sources"][0]["session"], 4)
        self.assertTrue(any("2905" in x.value for x in a.markdown))
        a.text_input[0].set_value("An unknown procedure")
        next(b for b in a.button if b.label == "Ask").click().run()
        self.assertFalse(a.exception)
        self.assertTrue(a.info)
        self.assertEqual(self.page("3_Knowledge_Map").metric[-1].value, "1")

    def test_interview(self):
        a = self.page("1_Interview")
        a.button[0].click().run()
        a.chat_input[0].set_value("The ageing report goes on the 5th.").run()
        self.assertFalse(a.exception)
        self.assertTrue(a.warning)
        next(b for b in a.button if b.label == "End session").click().run()
        self.assertTrue(a.success)
        self.assertEqual(self.page("3_Knowledge_Map").metric[0].value, "23")

    def test_examples(self):
        with patch.object(api, "preview", return_value=dict(notes=[], gaps=[])):
            for item in api.QUESTIONS:
                answer = api.ask(item["question"], True, demo=True)
                self.assertEqual([r["session"] for r in answer["sources"]], item["source_sessions"])
                self.assertEqual(answer["known"], bool(item["source_sessions"]))

    @patch("api_client.requests.request")
    def test_live(self, http):
        http.return_value.status_code = 200
        http.return_value.json.return_value = dict(answer="ok", known=True, sources=[], confidence="low", use_memory=False)
        api.ask("Example", False, demo=False)
        self.assertEqual(http.call_args.kwargs["json"], dict(question="Example", use_memory=False, asked_by="Anjali"))
        http.return_value.status_code = 503
        http.return_value.json.return_value = dict(detail="Unavailable")
        with self.assertRaisesRegex(api.BackendError, "Unavailable"):
            api.ask("Example", True, demo=False)

    @patch("api_client.requests.request")
    def test_resume_resolve_end(self, http):
        http.return_value.status_code = 200
        question = "When is the report due?"
        http.return_value.json.return_value = dict(session_id="abc", session_number=8,
            resumed=True, question=question, open_gaps=[question], covered_topics=[], gap_topics=["Reporting"])
        a = self.page("1_Interview", False)
        a.button[0].click().run()
        self.assertIn("Continuing session 8", a.info[0].value)
        self.assertEqual(http.call_args.kwargs["json"], {"expert": "Suresh"})
        self.assertTrue(http.call_args.args[1].endswith("/interview/start"))
        http.return_value.json.return_value = dict(next_question="Any changes?", stored_facts=["7th"],
            resolved_gaps=[question], contradictions=[], gap_topics=[])
        a.chat_input[0].set_value("7th").run()
        self.assertEqual(http.call_args.kwargs["json"], {"session_id":"abc", "answer":"7th"})
        self.assertTrue(http.call_args.args[1].endswith("/interview/answer"))
        self.assertTrue(any("Resolved" in x.value for x in a.success))
        http.return_value.json.return_value = dict(facts_stored=6, summary="Finished", session_number=8)
        next(b for b in a.button if b.label == "End session").click().run()
        self.assertEqual(http.call_args.kwargs["json"], {"session_id":"abc"})
        self.assertTrue(http.call_args.args[1].endswith("/interview/end"))
        self.assertIn("6 facts", a.success[0].value)
        self.assertEqual(http.call_count, 3)

    @patch("api_client.requests.request")
    def test_fact_refusal_and_update(self, http):
        http.return_value.status_code = 200
        a = self.page("2_Ask", False)
        http.return_value.json.return_value = dict(stored=False, message="Enter a fact.",
            topic=None, entity=None, fact=None, conflicts=[])
        a.text_area[0].set_value("Hello?")
        next(b for b in a.button if b.label == "Save to memory").click().run()
        self.assertFalse(a.exception)
        self.assertTrue(a.info)
        text = "Report due on the 8th"
        http.return_value.json.return_value = dict(stored=True, message="Saved", fact=text,
            topic="Reporting", entity="CFO", conflicts=[dict(old="7th", old_source="Suresh", resolution="Updated")])
        a.text_area[0].set_value(text)
        next(b for b in a.button if b.label == "Save to memory").click().run()
        self.assertEqual(http.call_args.kwargs["json"], dict(text=text, added_by="Anjali"))
        self.assertTrue(http.call_args.args[1].endswith("/facts"))
        self.assertTrue(a.success)
        self.assertIn("Updated", a.warning[0].value)
        self.assertEqual(http.call_count, 2)

    @patch("api_client.requests.request")
    def test_health_and_session_errors(self, http):
        api.live_health.clear()
        http.return_value.status_code = 200
        http.return_value.json.return_value = dict(status="degraded", memory_bank="accounts-team",
            llm="error", memory="ok", database="ok", errors={"llm":"Unavailable"})
        self.assertEqual(api.live_health(api.URL)["status"], "degraded")
        api.live_health.clear()
        for code in (404, 409, 503):
            http.return_value.status_code = code
            http.return_value.json.return_value = {"detail":"Session unavailable"}
            with self.assertRaisesRegex(api.BackendError, "Session unavailable") as err:
                api.request("/interview/end", {"session_id":"abc"})
            self.assertEqual(err.exception.status, code)

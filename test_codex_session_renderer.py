import importlib.util
from importlib.machinery import SourceFileLoader
import json
import re
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("codex-session-renderer")
LOADER = SourceFileLoader("session_renderer", str(SCRIPT))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
renderer = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(renderer)


class UserInputRenderingTests(unittest.TestCase):
    def test_timestamps_precede_sections_and_use_subscript(self) -> None:
        timestamp = "2026-08-19T10:01:00Z"
        formatted = renderer.format_timestamp(timestamp)
        section = renderer.render_section("Body", timestamp, "Heading", True, False)
        tool = renderer.render_function_call({"arguments": "{}"}, timestamp, False, True)

        self.assertEqual(section, f"<sub>{formatted}</sub>\n\n## Heading\n\nBody\n")
        self.assertEqual(tool, f"<sub>{formatted}</sub>\n\n> **Ran** `{{}}`\n")

    def test_renders_question_and_answer_without_tool_flags(self) -> None:
        records = [
            {"type": "session_meta", "payload": {"id": "test", "timestamp": "2026-08-19T10:00:00Z"}},
            {
                "type": "response_item",
                "timestamp": "2026-08-19T10:01:00Z",
                "payload": {
                    "type": "function_call",
                    "name": "request_user_input",
                    "call_id": "call_1",
                    "arguments": json.dumps({"questions": [{
                        "id": "scope", "header": "Scope", "question": "Which scope?",
                        "options": [{"label": "Small (Recommended)", "description": "Fast path"}],
                    }]}),
                },
            },
            {
                "type": "response_item",
                "timestamp": "2026-08-19T10:02:00Z",
                "payload": {
                    "type": "function_call_output", "call_id": "call_1",
                    "output": json.dumps({"answers": {"scope": {"answers": ["Small (Recommended)", "user_note: Keep it focused"]}}}),
                },
            },
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", encoding="utf-8") as session:
            for record in records:
                session.write(json.dumps(record) + "\n")
            session.flush()
            markdown = renderer.render_session(Path(session.name), False, False, False, False)
            timestamped = renderer.render_session(Path(session.name), False, False, False, False, True)

        self.assertIn("## Question: Scope", markdown)
        self.assertIn("Which scope?", markdown)
        self.assertIn("**Options:**", markdown)
        self.assertIn("**Small (Recommended)** — Fast path", markdown)
        self.assertIn("**Answer:** Small (Recommended)", markdown)
        self.assertIn("**Note:** Keep it focused", markdown)
        self.assertNotIn("## Answer: Scope", markdown)
        self.assertIn("- Started:", markdown)
        self.assertIn("- CLI Version: `unknown`\n\n## Question: Scope", markdown)
        self.assertNotIn("2026-08-19 10:01:00", markdown)
        self.assertNotIn("request_user_input", markdown)
        self.assertNotIn('"answers"', markdown)

        question_timestamp = renderer.format_timestamp("2026-08-19T10:01:00Z")
        self.assertIn(
            f"<sub>{question_timestamp}</sub>\n\n## Question: Scope",
            timestamped,
        )
        self.assertIn("- Started:", timestamped)

    def test_questionnaire_round_trip_and_validation(self) -> None:
        records = [
            {"type": "session_meta", "payload": {"id": "questionnaire-test"}},
            {
                "type": "response_item",
                "payload": {
                    "type": "function_call", "name": "request_user_input", "call_id": "call_1",
                    "arguments": json.dumps({"questions": [
                        {
                            "id": "scope", "header": "Scope", "question": "Which scope?",
                            "options": [
                                {"label": "Small", "description": "Fast path"},
                                {"label": "Large", "description": "Broad path"},
                            ],
                        },
                        {
                            "id": "owner", "header": "Owner", "question": "Who owns it?",
                            "options": [{"label": "Team", "description": "Shared ownership"}],
                        },
                    ]}),
                },
            },
            {
                "type": "response_item",
                "payload": {
                    "type": "function_call_output", "call_id": "call_1",
                    "output": json.dumps({"answers": {"scope": {"answers": ["Small", "user_note: Keep it narrow"]}}}),
                },
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            session_path = Path(directory) / "session.jsonl"
            session_path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
            questionnaire = renderer.render_questionnaire(session_path)
            self.assertIn("<!-- codex-questionnaire-session: questionnaire-test -->", questionnaire)
            self.assertIn("<!-- codex-question-id: scope; question-number: 1 -->", questionnaire)
            self.assertIn("## Scope", questionnaire)
            self.assertNotIn("## 1. Scope", questionnaire)
            self.assertIn("- [ ] Small\n  Fast path", questionnaire)
            self.assertIn("<summary>Show existing answer</summary>", questionnaire)
            self.assertIn("> **Answer:** Small", questionnaire)
            self.assertIn("_No recorded answer._", questionnaire)
            expanded = renderer.render_questionnaire(session_path, show_existing_answers=True)
            self.assertIn("<details open>", expanded)

            completed = questionnaire.replace("- [ ] Large", "- [x] Large").replace(
                "<!-- codex-note-start -->\n<!-- codex-note-end -->",
                "<!-- codex-note-start -->\nPrefer broader coverage\n<!-- codex-note-end -->",
                1,
            )
            responses = renderer.parse_questionnaire_responses(
                completed, renderer.collect_questionnaire_data(session_path)[1]
            )
            self.assertEqual(responses["scope"], {"choices": ["Large"], "note": "Prefer broader coverage"})
            self.assertEqual(responses["owner"], {"choices": [], "note": ""})

            original_finder = renderer.find_session_file
            renderer.find_session_file = lambda session_id: session_path
            try:
                completed_path = Path(directory) / "completed.md"
                completed_path.write_text(completed, encoding="utf-8")
                summary = renderer.render_questionnaire_summary(completed_path)
            finally:
                renderer.find_session_file = original_finder
            self.assertIn("**Comparison:** Differs from original", summary)
            self.assertIn("**Comparison:** Unanswered", summary)
            self.assertIn("**Respondent note:** Prefer broader coverage", summary)

            without_owner = re.sub(
                r"<!-- codex-question-id: owner; question-number: 2 -->.*\Z",
                "",
                completed,
                flags=re.DOTALL,
            )
            partial_responses = renderer.parse_questionnaire_responses(
                without_owner, renderer.collect_questionnaire_data(session_path)[1]
            )
            self.assertEqual(set(partial_responses), {"scope"})

            malformed = completed.replace("- [ ] Team", "- [ ] Different owner")
            with self.assertRaisesRegex(ValueError, "Checkboxes"):
                renderer.parse_questionnaire_responses(
                    malformed, renderer.collect_questionnaire_data(session_path)[1]
                )


if __name__ == "__main__":
    unittest.main()

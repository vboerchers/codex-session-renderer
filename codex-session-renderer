#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# codex resume 019dde73-bd64-7cc0-aa9f-f92dcbc2c8a0
SESSIONS_DIR = Path("~/.codex/sessions").expanduser()
MAX_TOOL_OUTPUT_CHARS = 4000


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render a Codex session from ~/.codex/sessions as Markdown."
    )
    parser.add_argument("session_id", nargs="?", help="Session id to render")
    parser.add_argument(
        "-t",
        "--include-tools",
        action="store_true",
        help="Include tool calls in the Markdown export",
    )
    parser.add_argument(
        "-r",
        "--include-tool-responses",
        action="store_true",
        help="Include tool outputs in the Markdown export",
    )
    parser.add_argument(
        "-i",
        "--include-init",
        action="store_true",
        help="Include initial repository bootstrap content such as AGENTS.md",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Include headings for assistant commentary and tool sections",
    )
    parser.add_argument(
        "--timestamps",
        action="store_true",
        help="Include timestamps throughout the export",
    )
    parser.add_argument(
        "--questionnaire",
        action="store_true",
        help="Generate a Markdown questionnaire from plan-mode questions",
    )
    parser.add_argument(
        "--show-existing-answers",
        action="store_true",
        help="Expand all existing-answer references in a questionnaire export",
    )
    parser.add_argument(
        "--summarize-questionnaire",
        metavar="FILE",
        help="Summarize a completed Markdown questionnaire",
    )
    return parser.parse_args()


def find_session_file(session_id: str) -> Path:
    matches = sorted(SESSIONS_DIR.rglob(f"*{session_id}*.jsonl"))
    if not matches:
        raise FileNotFoundError(f"No session file found for session id '{session_id}'.")
    if len(matches) > 1:
        joined = "\n".join(str(path) for path in matches)
        raise RuntimeError(
            f"Multiple session files matched session id '{session_id}':\n{joined}"
        )
    return matches[0]


def fenced_block(text: str, language: str = "") -> str:
    fence = "```"
    while fence in text:
        fence += "`"
    info = language if language else ""
    return f"{fence}{info}\n{text.rstrip()}\n{fence}"


def compact_json(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True)


def truncate_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    omitted = len(text) - limit
    return f"{text[:limit].rstrip()}\n\n...[truncated {omitted} characters]"


def blockquote(text: str) -> str:
    return "\n".join("> " if line == "" else f"> {line}" for line in text.splitlines())


def extract_text_parts(content: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for item in content:
        item_type = item.get("type")
        if item_type in {"input_text", "output_text"}:
            text = item.get("text", "")
            if text:
                parts.append(text)
        elif item_type == "input_image":
            image_url = item.get("image_url", "")
            parts.append(f"![input image]({image_url})" if image_url else "_[input image]_")
        elif item_type == "local_image":
            path = item.get("path", "")
            parts.append(f"`[local image] {path}`" if path else "_[local image]_")
        else:
            parts.append(f"`[{item_type or 'unknown content'}]`")
    return "\n\n".join(part for part in parts if part).strip()


def strip_codex_bootstrap(text: str, include_init: bool) -> str:
    environment_start = "<environment_context>"
    environment_end = "</environment_context>"
    if environment_start in text and environment_end in text:
        before, _, tail = text.partition(environment_start)
        _, _, after = tail.partition(environment_end)
        text = f"{before.rstrip()}\n\n{after.lstrip()}".strip()

    if not include_init and text.startswith("# AGENTS.md instructions"):
        instructions_end = "</INSTRUCTIONS>"
        if instructions_end in text:
            _, _, remainder = text.partition(instructions_end)
            return remainder.strip()
    return text


def format_timestamp(timestamp: str) -> str:
    if not timestamp:
        return ""

    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return timestamp.replace("T", " ")

    local_time = parsed.astimezone()
    return local_time.strftime("%Y-%m-%d %H:%M:%S")


def render_section(
    content: str,
    timestamp: str,
    heading: str | None,
    show_timestamp: bool,
    muted: bool,
) -> str:
    prefix = f"## {heading}\n\n" if heading else ""
    timestamp_block = f"<sub>{format_timestamp(timestamp)}</sub>\n\n" if show_timestamp else ""
    body = content.rstrip()
    if muted:
        body = blockquote(body)
    return f"{timestamp_block}{prefix}{body}\n"


def render_message(
    payload: dict[str, Any],
    timestamp: str,
    include_init: bool,
    verbose: bool,
    timestamps: bool,
) -> str | None:
    role_value = payload.get("role", "unknown")
    if role_value not in {"user", "assistant"}:
        return None

    role = role_value.capitalize()
    phase = payload.get("phase")
    content = extract_text_parts(payload.get("content", []))
    if role_value == "user":
        content = strip_codex_bootstrap(content, include_init)
    if not content:
        return None

    heading: str | None
    if role_value == "assistant" and phase == "commentary" and not verbose:
        heading = None
    else:
        heading = role if not phase else f"{role} ({phase})"

    show_timestamp = timestamps
    muted = role_value == "assistant" and not verbose
    return render_section(content, timestamp, heading, show_timestamp, muted)


def render_function_call(
    payload: dict[str, Any],
    timestamp: str,
    verbose: bool,
    timestamps: bool,
) -> str:
    name = payload.get("name", "unknown")
    arguments = payload.get("arguments", "")
    body = ""
    if isinstance(arguments, str):
        try:
            parsed_arguments = json.loads(arguments)
        except json.JSONDecodeError:
            parsed_arguments = None

        if isinstance(parsed_arguments, dict) and "cmd" in parsed_arguments:
            body = str(parsed_arguments["cmd"])
        else:
            body = arguments
    elif isinstance(arguments, dict) and "cmd" in arguments:
        body = str(arguments["cmd"])
    else:
        body = compact_json(arguments)

    if not verbose:
        timestamp_prefix = f"<sub>{format_timestamp(timestamp)}</sub>\n\n" if timestamps else ""
        return f"{timestamp_prefix}> **Ran** `{body}`\n"

    heading = f"Tool Call: `{name}`" if verbose else None
    return render_section(fenced_block(body), timestamp, heading, timestamps, not verbose)


def render_function_call_output(
    payload: dict[str, Any],
    timestamp: str,
    verbose: bool,
    timestamps: bool,
) -> str:
    call_id = payload.get("call_id", "unknown")
    output = payload.get("output", "")
    output_text = output if isinstance(output, str) else compact_json(output)
    output_text = truncate_text(output_text, MAX_TOOL_OUTPUT_CHARS)
    heading = f"Tool Output: `{call_id}`" if verbose else None
    return render_section(fenced_block(output_text), timestamp, heading, timestamps, not verbose)


def parse_user_input_questions(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract valid question dictionaries from a request_user_input call."""
    arguments = payload.get("arguments", "")
    try:
        request = json.loads(arguments) if isinstance(arguments, str) else arguments
    except json.JSONDecodeError:
        return []

    questions = request.get("questions") if isinstance(request, dict) else None
    if not isinstance(questions, list):
        return []
    return [
        question
        for question in questions
        if isinstance(question, dict)
        and isinstance(question.get("id"), str)
        and isinstance(question.get("question"), str)
        and question["question"]
    ]


def parse_user_input_answers(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Extract answer dictionaries from a request_user_input response."""
    output = payload.get("output", "")
    try:
        response = json.loads(output) if isinstance(output, str) else output
    except json.JSONDecodeError:
        return {}

    answers = response.get("answers") if isinstance(response, dict) else None
    if not isinstance(answers, dict):
        return {}
    return {
        question_id: answer
        for question_id, answer in answers.items()
        if isinstance(question_id, str) and isinstance(answer, dict)
    }


def render_user_input_request(
    payload: dict[str, Any], timestamp: str, include_timestamp: bool
) -> tuple[str, dict[str, dict[str, Any]]] | None:
    """Render a plan-mode question and retain its metadata for the response."""
    questions = parse_user_input_questions(payload)
    if not questions:
        return None

    rendered: list[str] = []
    by_id: dict[str, dict[str, Any]] = {}
    for question in questions:
        question_id = question.get("id")
        by_id[question_id] = question
        prompt = question["question"]
        title = question.get("header") or question_id or "Question"
        body = prompt
        options = question.get("options")
        if isinstance(options, list):
            option_lines: list[str] = []
            for option in options:
                if not isinstance(option, dict):
                    continue
                label = option.get("label")
                if not isinstance(label, str) or not label:
                    continue
                description = option.get("description")
                suffix = f" — {description}" if isinstance(description, str) and description else ""
                option_lines.append(f"- **{label}**{suffix}")
            if option_lines:
                body += "\n\n**Options:**\n\n" + "\n".join(option_lines)
        rendered.append(render_section(body, timestamp, f"Question: {title}", include_timestamp, False))

    return ("\n".join(rendered), by_id) if rendered else None


def render_user_input_response(
    payload: dict[str, Any], timestamp: str, questions: dict[str, dict[str, Any]]
) -> str | None:
    """Render the answer to a preceding request_user_input call."""
    answers = parse_user_input_answers(payload)
    if not answers:
        return None

    rendered: list[str] = []
    for question_id, answer in answers.items():
        if not isinstance(answer, dict):
            continue
        values = answer.get("answers")
        if not isinstance(values, list) or not values:
            continue
        question = questions.get(question_id, {})
        title = question.get("header") or question_id
        choices = [value for value in values if isinstance(value, str) and not value.startswith("user_note:")]
        notes = [value.removeprefix("user_note:").strip() for value in values if isinstance(value, str) and value.startswith("user_note:")]
        body_parts = [f"**Answer:** {choice}" for choice in choices]
        body_parts.extend(f"**Note:** {note}" for note in notes if note)
        if body_parts:
            rendered.append("\n\n".join(body_parts) + "\n")
    return "\n".join(rendered) if rendered else None


def collect_questionnaire_data(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Collect plan-mode questions and their recorded answers in session order."""
    session_meta: dict[str, Any] | None = None
    interactions: list[dict[str, Any]] = []
    pending: dict[str, list[dict[str, Any]]] = {}

    with path.open(encoding="utf-8") as handle:
        for raw_line in handle:
            if not raw_line.strip():
                continue
            item = json.loads(raw_line)
            if item.get("type") == "session_meta":
                session_meta = item.get("payload", {})
                continue
            if item.get("type") != "response_item":
                continue

            payload = item.get("payload", {})
            if payload.get("type") == "function_call" and payload.get("name") == "request_user_input":
                questions = parse_user_input_questions(payload)
                if not questions:
                    continue
                entries = [{"question": question, "answer": None} for question in questions]
                interactions.extend(entries)
                call_id = payload.get("call_id")
                if isinstance(call_id, str):
                    pending[call_id] = entries
            elif payload.get("type") == "function_call_output":
                call_id = payload.get("call_id")
                if not isinstance(call_id, str) or call_id not in pending:
                    continue
                answers = parse_user_input_answers(payload)
                for entry in pending.pop(call_id):
                    entry["answer"] = answers.get(entry["question"]["id"])

    if session_meta is None:
        raise RuntimeError(f"Session metadata missing in '{path}'.")
    seen_ids: set[str] = set()
    for entry in interactions:
        question_id = entry["question"]["id"]
        if question_id in seen_ids:
            raise ValueError(f"Question id '{question_id}' occurs more than once in '{path}'.")
        seen_ids.add(question_id)
    return session_meta, interactions


def answer_parts(answer: dict[str, Any] | None) -> tuple[list[str], str]:
    values = answer.get("answers") if isinstance(answer, dict) else []
    if not isinstance(values, list):
        return [], ""
    choices = [value for value in values if isinstance(value, str) and not value.startswith("user_note:")]
    notes = [
        value.removeprefix("user_note:").strip()
        for value in values
        if isinstance(value, str) and value.startswith("user_note:")
    ]
    return choices, "\n".join(note for note in notes if note)


def render_answer_reference(answer: dict[str, Any] | None) -> str:
    choices, note = answer_parts(answer)
    if not choices and not note:
        return "_No recorded answer._"
    parts = [f"**Answer:** {choice}" for choice in choices]
    if note:
        parts.append(f"**Note:** {note}")
    return blockquote("\n\n".join(parts))


def render_questionnaire(path: Path, show_existing_answers: bool = False) -> str:
    session_meta, interactions = collect_questionnaire_data(path)
    session_id = session_meta.get("id", "unknown")
    sections = [
        "# Questionnaire",
        "",
        f"<!-- codex-questionnaire-session: {session_id} -->",
        "<!-- codex-questionnaire-version: 1 -->",
        "",
        "This questionnaire is for subject-matter experts and other collaborators to provide "
        "an independent view on the open decisions. Select every applicable option and write "
        "any context between the note markers. Existing answers are reference material only; "
        "they are visually hidden by default, not confidential.",
    ]
    for number, entry in enumerate(interactions, start=1):
        question = entry["question"]
        question_id = question["id"]
        title = question.get("header") or question_id
        lines = [
            f"<!-- codex-question-id: {question_id}; question-number: {number} -->",
            f"## {title}",
            "",
            question["question"],
            "",
            "**Options:**",
            "",
        ]
        for option in question.get("options", []):
            if not isinstance(option, dict) or not isinstance(option.get("label"), str):
                continue
            lines.append(f"- [ ] {option['label']}")
            description = option.get("description")
            if isinstance(description, str) and description:
                lines.append(f"  {description}")
        lines.extend(
            [
                "",
                "**Your note:**",
                "<!-- codex-note-start -->",
                "<!-- codex-note-end -->",
                "",
                "<details open>" if show_existing_answers else "<details>",
                "<summary>Show existing answer</summary>",
                "",
                render_answer_reference(entry["answer"]),
                "",
                "</details>",
            ]
        )
        sections.extend(["", "\n".join(lines)])
    return "\n".join(sections).rstrip() + "\n"


def parse_questionnaire_responses(
    questionnaire: str, interactions: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    session_marker = re.search(r"<!-- codex-questionnaire-session: ([^\s]+) -->", questionnaire)
    if not session_marker:
        raise ValueError("Questionnaire session marker is missing.")
    expected = {entry["question"]["id"]: entry["question"] for entry in interactions}
    sections = list(
        re.finditer(
            r"<!-- codex-question-id: ([^\s;]+); question-number: \d+ -->\n"
            r"(.*?)(?=<!-- codex-question-id:|\Z)",
            questionnaire,
            re.DOTALL,
        )
    )
    if not sections:
        raise ValueError("Questionnaire contains no question sections.")

    responses: dict[str, dict[str, Any]] = {}
    for section in sections:
        question_id, body = section.group(1), section.group(2)
        if question_id not in expected or question_id in responses:
            raise ValueError(f"Unknown or duplicate question id '{question_id}'.")
        expected_labels = [
            option["label"]
            for option in expected[question_id].get("options", [])
            if isinstance(option, dict) and isinstance(option.get("label"), str)
        ]
        boxes = re.findall(r"(?m)^- \[([ xX])\] (.+)$", body)
        labels = [label.rstrip() for _, label in boxes]
        if labels != expected_labels:
            raise ValueError(f"Checkboxes for question '{question_id}' are malformed.")
        note_match = re.search(
            r"<!-- codex-note-start -->\n(.*?)<!-- codex-note-end -->", body, re.DOTALL
        )
        if not note_match:
            raise ValueError(f"Note field for question '{question_id}' is malformed.")
        responses[question_id] = {
            "choices": [label for mark, label in boxes if mark.lower() == "x"],
            "note": note_match.group(1).strip(),
        }
    return responses


def render_questionnaire_summary(questionnaire_path: Path) -> str:
    questionnaire = questionnaire_path.read_text(encoding="utf-8")
    marker = re.search(r"<!-- codex-questionnaire-session: ([^\s]+) -->", questionnaire)
    if not marker:
        raise ValueError("Questionnaire session marker is missing.")
    session_id = marker.group(1)
    session_path = find_session_file(session_id)
    _, interactions = collect_questionnaire_data(session_path)
    responses = parse_questionnaire_responses(questionnaire, interactions)

    sections = ["# Questionnaire responses", "", f"- Source session: `{session_id}`"]
    for entry in interactions:
        question = entry["question"]
        response = responses.get(question["id"])
        if response is None:
            continue
        original_choices, original_note = answer_parts(entry["answer"])
        is_unanswered = not response["choices"] and not response["note"]
        if is_unanswered:
            status = "Unanswered"
        elif not original_choices and not original_note:
            status = "New answer"
        elif response["choices"] == original_choices and response["note"] == original_note:
            status = "Matches original"
        else:
            status = "Differs from original"
        title = question.get("header") or question["id"]
        response_text = "\n\n".join(f"**Respondent answer:** {choice}" for choice in response["choices"])
        if response["note"]:
            response_text += ("\n\n" if response_text else "") + f"**Respondent note:** {response['note']}"
        if not response_text:
            response_text = "**Respondent answer:** _No answer provided._"
        sections.extend(
            [
                "",
                f"## {title}",
                "",
                question["question"],
                "",
                response_text,
                "",
                "**Your previous answer:**",
                "",
                render_answer_reference(entry["answer"]),
                "",
                f"**Comparison:** {status}",
            ]
        )
    return "\n".join(sections).rstrip() + "\n"


def render_session(
    path: Path,
    include_tools: bool,
    include_tool_responses: bool,
    include_init: bool,
    verbose: bool,
    timestamps: bool = False,
) -> str:
    sections: list[str] = []
    session_meta: dict[str, Any] | None = None
    pending_user_input: dict[str, dict[str, dict[str, Any]]] = {}

    with path.open(encoding="utf-8") as handle:
        for raw_line in handle:
            if not raw_line.strip():
                continue
            item = json.loads(raw_line)
            record_type = item.get("type")
            payload = item.get("payload", {})
            timestamp = item.get("timestamp", "")

            if record_type == "session_meta":
                session_meta = payload
                continue

            if record_type != "response_item":
                continue

            payload_type = payload.get("type")
            if payload_type == "message":
                rendered = render_message(payload, timestamp, include_init, verbose, timestamps)
                if rendered:
                    sections.append(rendered)
            elif payload_type == "function_call" and payload.get("name") == "request_user_input":
                rendered_request = render_user_input_request(payload, timestamp, timestamps)
                if rendered_request:
                    rendered, questions = rendered_request
                    call_id = payload.get("call_id")
                    if isinstance(call_id, str):
                        pending_user_input[call_id] = questions
                    sections.append(rendered)
                elif include_tools:
                    sections.append(render_function_call(payload, timestamp, verbose, timestamps))
            elif payload_type == "function_call_output" and payload.get("call_id") in pending_user_input:
                questions = pending_user_input.pop(payload["call_id"])
                rendered = render_user_input_response(payload, timestamp, questions)
                if rendered:
                    sections.append(rendered)
                elif include_tool_responses:
                    sections.append(
                        render_function_call_output(payload, timestamp, verbose, timestamps)
                    )
            elif include_tools and payload_type == "function_call":
                sections.append(render_function_call(payload, timestamp, verbose, timestamps))
            elif include_tool_responses and payload_type == "function_call_output":
                sections.append(
                    render_function_call_output(payload, timestamp, verbose, timestamps)
                )
    if session_meta is None:
        raise RuntimeError(f"Session metadata missing in '{path}'.")

    session_id = session_meta.get("id", "unknown")
    started_at = session_meta.get("timestamp", "unknown")
    cwd = session_meta.get("cwd", "unknown")
    cli_version = session_meta.get("cli_version", "unknown")
    originator = session_meta.get("originator", "unknown")
    source = session_meta.get("source", "unknown")

    header_lines = [
        f"# Session {session_id}",
        "",
        f"- Started: `{format_timestamp(started_at)}`",
    ]
    header_lines.extend(
        [
            f"- File: `{path}`",
            f"- CWD: `{cwd}`",
            f"- Originator: `{originator}`",
            f"- Source: `{source}`",
            f"- CLI Version: `{cli_version}`",
        ]
    )
    header_lines.extend(["", ""])
    header = "\n".join(header_lines)
    return header + "\n".join(sections).rstrip() + "\n"


def main() -> int:
    args = parse_args()
    try:
        if args.questionnaire and args.summarize_questionnaire:
            raise ValueError("Use either --questionnaire or --summarize-questionnaire, not both.")
        if args.show_existing_answers and not args.questionnaire:
            raise ValueError("--show-existing-answers requires --questionnaire.")
        if args.questionnaire:
            if not args.session_id:
                raise ValueError("A session id is required with --questionnaire.")
            markdown = render_questionnaire(
                find_session_file(args.session_id),
                show_existing_answers=args.show_existing_answers,
            )
        elif args.summarize_questionnaire:
            if args.session_id:
                raise ValueError("Do not provide a session id with --summarize-questionnaire.")
            markdown = render_questionnaire_summary(Path(args.summarize_questionnaire))
        else:
            if not args.session_id:
                raise ValueError("A session id is required.")
            session_file = find_session_file(args.session_id)
            markdown = render_session(
                session_file,
                include_tools=args.include_tools,
                include_tool_responses=args.include_tool_responses,
                include_init=args.include_init,
                verbose=args.verbose,
                timestamps=args.timestamps,
            )
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

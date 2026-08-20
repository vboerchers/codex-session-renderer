# codex-session-to-markdown

Render local Codex CLI session files from `~/.codex/sessions` as readable Markdown.

## Usage

The script writes Markdown to standard output. Save an export with shell redirection:

```sh
codex-session-to-markdown.py SESSION_ID > session.md
```

The normal export includes user and assistant messages. Plan-mode questions and answers are rendered as readable Markdown rather than raw tool JSON.

Optional flags:

```sh
# Include raw tool calls and their outputs
codex-session-to-markdown.py -t -r SESSION_ID > session-with-tools.md

# Include Codex bootstrap instructions
codex-session-to-markdown.py --include-init SESSION_ID > complete-session.md

# Add compact timestamps before rendered sections
codex-session-to-markdown.py --timestamps SESSION_ID > timed-session.md

# Add headings for assistant commentary and tool sections
codex-session-to-markdown.py --verbose SESSION_ID > verbose-session.md
```

## Questionnaires

Architecture and product decisions often need input from domain experts, technical specialists, or other stakeholders who were not part of the Codex session. The questionnaire gives them the original questions and choices in a form they can complete independently, while retaining the session owner's prior answer as optional context.

Create a shareable Markdown questionnaire from every plan-mode question in a session:

```sh
codex-session-to-markdown.py --questionnaire SESSION_ID > questionnaire.md
```

Recipients select one or more checkbox options and add context between the `codex-note-start` and `codex-note-end` markers. Existing session answers appear as quoted, collapsed “Show existing answer” references. They are visually hidden only, not confidential.

To give a reviewer all prior answers as visible context, export them expanded:

```sh
codex-session-to-markdown.py --questionnaire --show-existing-answers SESSION_ID > questionnaire-with-context.md
```

After receiving the completed file, produce a comparison report:

```sh
codex-session-to-markdown.py --summarize-questionnaire questionnaire.md > responses.md
```

The report compares each response to the original session answer and labels it as matching, different, new, or unanswered. The original Codex session is never modified.

## Tests

Run the standard-library test suite from this directory:

```sh
python3 -m unittest -v test_codex_session_to_markdown.py
```

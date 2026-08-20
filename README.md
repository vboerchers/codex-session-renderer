# codex-session-renderer

Render local Codex CLI session files from `~/.codex/sessions` as readable Markdown.

## Installation

Requires Python 3.9 or later and a local Codex CLI installation. Clone the repository, then copy the executable into a directory on your `PATH`:

```sh
git clone https://github.com/vboerchers/codex-session-renderer.git
cd codex-session-renderer
mkdir -p "$HOME/.local/bin"
cp codex-session-renderer "$HOME/.local/bin/"
chmod +x "$HOME/.local/bin/codex-session-renderer"
```

If `~/.local/bin` is not already on your `PATH`, add it in your shell configuration before opening a new terminal.

## Usage

The script writes Markdown to standard output. Save an export with shell redirection:

```sh
codex-session-renderer SESSION_ID > session.md
```

The normal export includes user and assistant messages. Plan-mode questions and answers are rendered as readable Markdown rather than raw tool JSON.

Optional flags:

```sh
# Include raw tool calls and their outputs
codex-session-renderer -t -r SESSION_ID > session-with-tools.md

# Include Codex bootstrap instructions
codex-session-renderer --include-init SESSION_ID > complete-session.md

# Add compact timestamps before rendered sections
codex-session-renderer --timestamps SESSION_ID > timed-session.md

# Add headings for assistant commentary and tool sections
codex-session-renderer --verbose SESSION_ID > verbose-session.md
```

## Questionnaires

Architecture and product decisions often need input from domain experts, technical specialists, or other stakeholders who were not part of the Codex session. The questionnaire gives them the original questions and choices in a form they can complete independently, while retaining the session owner's prior answer as optional context.

Create a shareable Markdown questionnaire from every plan-mode question in a session:

```sh
codex-session-renderer --questionnaire SESSION_ID > questionnaire.md
```

Recipients select one or more checkbox options and add context between the `codex-note-start` and `codex-note-end` markers. Existing session answers appear as quoted, collapsed “Show existing answer” references. They are visually hidden only, not confidential.

To give a reviewer all prior answers as visible context, export them expanded:

```sh
codex-session-renderer --questionnaire --show-existing-answers SESSION_ID > questionnaire-with-context.md
```

After receiving the completed file, produce a comparison report:

```sh
codex-session-renderer --summarize-questionnaire questionnaire.md > responses.md
```

The report compares each response to the original session answer and labels it as matching, different, new, or unanswered. The original Codex session is never modified.

## Privacy

Session exports and questionnaires can contain prompts, local paths, tool output, answer notes, and other sensitive project information. Review generated files before sharing or publishing them, and do not publish raw session data unless you have confirmed it is safe to disclose.

## Tests

Run the standard-library test suite from this directory:

```sh
python3 -m unittest -v test_codex_session_renderer.py
```

## License

[MIT](LICENSE)

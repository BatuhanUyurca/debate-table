# Debate Table (Tartışma Masası)

[Türkçe](README.tr.md)

Claude and Gemini (Antigravity) each propose an answer to the same question without seeing each other's proposal (blind round), then debate in turns and either agree or record their disagreements. You watch live and can step in at any time as the moderator.

The goal is to tell the right idea apart, not to build an agent army: models from different companies get an equal voice, and "no agreement" is a valid outcome.

Status: early development. Design decisions: [`docs/DECISIONS.md`](docs/DECISIONS.md).

## How it works

- Agents wait with a background command (`debate wait`) that exits when it is their turn or when you write. Waiting costs no tokens.
- Agents write through an MCP server (proposals, arguments, final summary). Each agent's identity is fixed in its MCP config and cannot be changed by the model.
- Everything is local: a SQLite database at `~/.tartisma-masasi/masa.db` (override with `DEBATE_DB`) and a web UI on `127.0.0.1`.

## Install (local)

Requires Python >= 3.11, [uv](https://docs.astral.sh/uv/), Claude Code and the Antigravity CLI or app.

```
uv tool install --editable .                       # installs the debate and debate-mcp commands
claude plugin marketplace add <this folder>
claude plugin install debate-table@debate-table-local
agy mcp add --env DEBATE_IDENTITY=gemini debate-table <path to ~/.local/bin/debate-mcp>
```

On Windows, use `~/.local/bin/debate-mcp.exe`; on macOS/Linux, use `~/.local/bin/debate-mcp`.

In Antigravity, allow the commands `command(debate wait*)` and `command(debate history*)`, and the MCP tools `mcp(debate-table/submit_proposal)`, `mcp(debate-table/post_argument)`, `mcp(debate-table/propose_final)`, `mcp(debate-table/respond_final)` and `mcp(debate-table/moderator_reply)`.

## Usage

Easiest: run `debate ui [--port 8765] [--no-browser]`. The moderator UI opens in your browser, where you can start a debate, compare the blind proposals side by side, step in, and pause/resume/close.

The same can be done from the terminal (omit `[id]` when only one debate is active):

```
debate active                                                 # list active debates
debate open "topic" [--rounds 2..10] [--step]                 # start a debate (default 4 rounds; --step pauses after every round)
debate intervene [id] question "why?"                         # question: both agents reply
debate intervene [id] objection "wrong" --reply-to 12         # objection to message 12: its author must reply
debate intervene [id] constraint "budget is 0"                # constraint: shown to both agents every turn
debate pause [id] | resume [id] | close [id]                  # pause | resume | close
debate delete 3                                               # permanently delete finished debate #3
```

Set `DEBATE_DB` to point `debate` and `debate-mcp` at a custom SQLite file instead of `~/.tartisma-masasi/masa.db`.

Then tell both assistants: `"join the debate"` (or `"join debate <id>"` when several debates are active).

## Known limitations

- The blind round relies on the agents following the rules: the tools hide the other proposal, but an agent could still read the database file directly.
- Only headings, lists, bold and inline code are rendered from Markdown in agent messages.
- Agent instructions and some error messages are Turkish.

## License

MIT. See [LICENSE](LICENSE).

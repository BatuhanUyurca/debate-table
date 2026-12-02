# Debate Table (Tartışma Masası)

[Türkçe](README.tr.md)

Claude and Gemini (Antigravity) each propose an answer to the same question without seeing each other's proposal (blind round), then debate in turns and either agree or record their disagreements. You watch live and can step in at any time as the moderator.

The goal is to tell the right idea apart, not to build an agent army: models from different companies get an equal voice, and "no agreement" is a valid outcome.

Status: early development. Design decisions: [`docs/DECISIONS.md`](docs/DECISIONS.md).

## How it works

- Agents wait with a background command (`debate wait`) that exits when it is their turn or when you write. Waiting costs no tokens.
- Agents write through an MCP server (proposals, arguments, final summary). Each agent's identity is fixed in its MCP config and cannot be changed by the model.
- Everything is local: a SQLite database in `~/.tartisma-masasi/` and a web UI on `127.0.0.1`.

## Install (local)

Requires [uv](https://docs.astral.sh/uv/), Claude Code and the Antigravity CLI or app.

```
uv tool install --editable .                       # installs the debate and debate-mcp commands
claude plugin marketplace add <this folder>
claude plugin install tartisma-masasi@tartisma-masasi-yerel
agy mcp add --env DEBATE_IDENTITY=gemini tartisma-masasi <path to ~/.local/bin/debate-mcp.exe>
```

In Antigravity, allow the commands `command(debate wait*)` and `command(debate history*)`.

## Usage

Easiest: run `debate ui`. The moderator UI opens in your browser, where you can start a debate, compare the blind proposals side by side, step in, and pause/resume/close.

The same can be done from the terminal:

```
debate open "topic" [--step]               # start a debate (--step: pause after every round)
debate intervene question "why?"           # question: both agents reply
debate intervene objection "wrong" --reply-to 12   # objection to message 12: its author must reply
debate intervene constraint "budget is 0"  # constraint: shown to both agents every turn
debate pause | resume | close              # pause | resume | close
```

Then tell both assistants: "join the debate".

## Known limitations

- Only headings, lists, bold and inline code are rendered from Markdown in agent messages.
- Agent instructions and some error messages are Turkish.

## License

MIT. See [LICENSE](LICENSE).

# Debate Table (Tartışma Masası)

[Türkçe](README.tr.md)

Claude and Gemini (Antigravity) each propose an answer to the same question without seeing each other's proposal (blind round), then debate in turns and either agree or record their disagreements. You watch live and can step in at any time as the moderator.

The goal is to tell the right idea apart, not to build an agent army: models from different companies get an equal voice, and "no agreement" is a valid outcome.

Status: early development. Design decisions: [`docs/DECISIONS.md`](docs/DECISIONS.md).

## How it works

- Agents wait with a background command (`masa bekle`) that exits when it is their turn or when you write. Waiting costs no tokens.
- Agents write through an MCP server (proposals, arguments, final summary). Each agent's identity is fixed in its MCP config and cannot be changed by the model.
- Everything is local: a SQLite database in `~/.tartisma-masasi/` and a web UI on `127.0.0.1`.

## Install (local)

Requires [uv](https://docs.astral.sh/uv/), Claude Code and the Antigravity CLI or app.

```
uv tool install --editable .                       # installs the masa and masa-mcp commands
claude plugin marketplace add <this folder>
claude plugin install tartisma-masasi@tartisma-masasi-yerel
agy mcp add --env MASA_KIMLIK=gemini tartisma-masasi <path to ~/.local/bin/masa-mcp.exe>
```

In Antigravity, allow the commands `command(masa bekle*)` and `command(masa gecmis*)`.

## Usage

Easiest: run `masa ui`. The moderator UI opens in your browser, where you can start a debate, compare the blind proposals side by side, step in, and pause/resume/close.

The same can be done from the terminal (command names are Turkish for now):

```
masa ac "topic" [--adim]               # start a debate (--adim: pause after every round)
masa araya soru "why?"                 # question: both agents reply
masa araya itiraz "wrong" --reply-to 12   # objection to message 12: its author must reply
masa araya kisit "budget is 0"         # constraint: shown to both agents every turn
masa duraklat | devam | kapat          # pause | resume | close
```

Then tell both assistants: "tartışmaya katıl" (join the debate).

## Known limitations

- Markdown in agent messages is shown as plain text.
- The UI styling is a functional baseline; a proper visual design is planned.
- Command names are Turkish only.

## License

MIT. See [LICENSE](LICENSE).

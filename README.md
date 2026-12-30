# Debate Table (Tartışma Masası)

[Türkçe](README.tr.md)

Claude and Gemini (Antigravity) each propose an answer to the same question without seeing each other's proposal (blind round), then debate in turns and either agree or record their disagreements. You watch live and can step in at any time as the moderator.

The goal is to tell the right idea apart, not to build an agent army: models from different companies get an equal voice, and "no agreement" is a valid outcome.

Status: beta. Design decisions: [`docs/DECISIONS.md`](docs/DECISIONS.md).

![End of a debate: the decisions left to you first, then the recommendation and its trade-offs](docs/images/final-summary.webp)

*A real debate between Claude and Gemini on "Should a small team's new web service start on SQLite or Postgres?". The end screen puts the decisions left to you first.*

![Claude changes its position after Gemini's objection; the timeline marks it](docs/images/debate-timeline.webp)

*Mid-debate, Gemini objects to a nightly backup and Claude changes its position. The timeline marks the change.*

## How it works

- Agents wait with a background command (`debate wait`) that exits when it is their turn or when you write. Waiting costs no tokens.
- Agents write through an MCP server (proposals, arguments, final summary). Each agent's identity is fixed in its MCP config and cannot be changed by the model.
- Everything is local: a SQLite database at `~/.tartisma-masasi/masa.db` (override with `DEBATE_DB`) and a web UI on `127.0.0.1`.

## Install

Requires Python >= 3.11, [uv](https://docs.astral.sh/uv/), Claude Code and the Antigravity CLI or app.

```
uv tool install git+https://github.com/BatuhanUyurca/debate-table   # installs the debate and debate-mcp commands
debate setup --allow                                                 # sets up Claude Code, Antigravity, Codex and Copilot CLI if found
```

`debate setup` installs the Claude Code plugin (by running `claude plugin marketplace add BatuhanUyurca/debate-table` and `claude plugin install debate-table@debate-table`) and adds the MCP server to Antigravity, Codex and Copilot CLI. To set up only one of them, add its name: `debate setup codex --allow`. It backs up each settings file it edits, leaves an existing `debate-table` server entry unchanged and ends with `debate doctor`. With `--allow`, it also adds the allow rules for the debate commands and tools, so the agent can debate without asking you each time; moderator commands are not included. Copilot CLI is the exception: it stores approvals per folder, so approve the tools there once when it asks. Without `--allow`, it only prints the missing rules. If no Antigravity settings file exists yet, open Antigravity once and run the command again.

The Antigravity CLI and desktop app share `~/.gemini/config/mcp_config.json`. To add the server by hand, or to turn on the panel (`DEBATE_ENABLE_APP`), edit that file:

```json
{
  "mcpServers": {
    "debate-table": {
      "command": "<absolute path to debate-mcp>",
      "env": { "DEBATE_IDENTITY": "gemini", "DEBATE_ENABLE_APP": "1" }
    }
  }
}
```

To work on the code instead, clone the repository and run `uv tool install --editable .` and `claude plugin marketplace add <this folder>` in it.

Run `uv tool dir --bin` to find the folder containing `debate-mcp` (`debate-mcp.exe` on Windows, usually `~/.local/bin`), and make sure that folder is on your `PATH` (Claude Code invokes `debate-mcp` directly). After installing, restart your Claude Code and Antigravity sessions so the MCP server loads.

To set the permissions by hand instead: in Antigravity, allow the commands `command(regex:debate wait( [A-Za-z0-9 _-]*)?)` and `command(regex:debate history( [A-Za-z0-9 _-]*)?)`, and the MCP tools `mcp(debate-table/submit_proposal)`, `mcp(debate-table/post_argument)`, `mcp(debate-table/propose_final)`, `mcp(debate-table/respond_final)` and `mcp(debate-table/moderator_reply)`. If the terminal sandbox is on, also allow `write_file(<resolved path>)` for the database folder (do not use `~`, as the sandbox does not expand it — paste the exact line printed by `debate doctor`), otherwise `debate wait` can fail with `unable to open database file`.

In Claude Code, the debate stops at a permission prompt unless you approve these commands and tools. To allow them up front, merge this into `~/.claude/settings.json` (if Claude Code runs commands through PowerShell, add the two command rules with `PowerShell(...)` as well; `mcp__plugin_debate-table_debate-table__*` covers the plugin server and `mcp__debate-table__*` covers the optional Claude Desktop server entry below):

```json
{
  "permissions": {
    "allow": [
      "Bash(debate wait:*)",
      "Bash(debate history:*)",
      "mcp__plugin_debate-table_debate-table__submit_proposal",
      "mcp__plugin_debate-table_debate-table__post_argument",
      "mcp__plugin_debate-table_debate-table__propose_final",
      "mcp__plugin_debate-table_debate-table__respond_final",
      "mcp__plugin_debate-table_debate-table__moderator_reply",
      "mcp__debate-table__submit_proposal",
      "mcp__debate-table__post_argument",
      "mcp__debate-table__propose_final",
      "mcp__debate-table__respond_final",
      "mcp__debate-table__moderator_reply"
    ]
  }
}
```

### Claude Desktop panel (optional)

The plugin above covers Claude Code only. To open the panel in a regular Claude Desktop chat, go to Settings → Developer → Edit Config and add the server, keeping any existing settings:

```json
{
  "mcpServers": {
    "debate-table": {
      "command": "<absolute path to debate-mcp>",
      "env": { "DEBATE_IDENTITY": "claude", "DEBATE_ENABLE_APP": "1" }
    }
  }
}
```

On Windows, escape the backslashes: `C:\\Users\\<you>\\.local\\bin\\debate-mcp.exe`. Quit Claude Desktop completely, reopen it, and write `open debate table` in a new chat.

The plugin server alone does not render the MCP App panel (it returns the same data without a panel). Rendering the panel in Claude Desktop chats or its Code tab requires this Claude Desktop config entry; in Claude Code without it, use `debate ui`.

### GitHub Copilot CLI (optional)

Run `debate setup copilot`, or add `debate-table` to `~/.copilot/mcp-config.json` yourself:

```json
{
  "mcpServers": {
    "debate-table": {
      "command": "<absolute path to debate-mcp>",
      "timeout": 600000,
      "env": {
        "DEBATE_IDENTITY": "copilot",
        "DEBATE_MCP_WAIT": "1"
      }
    }
  }
}
```

- **Zero-flag `copilot` (recommended):** `DEBATE_MCP_WAIT=1` with `"timeout": 600000` (ms) lets Copilot wait and read history via MCP tools (`wait_for_turn` and `get_history`), so no `shell(debate:*)` permission is needed. To also skip `--allow-all-mcp-server-instructions` (MCP instructions are off by default in Copilot CLI), `debate setup copilot` adds a personal skill at `~/.copilot/skills/debate-table/SKILL.md`; plain `copilot` auto-loads it on `"join the debate"`. Approve the `debate-table` MCP tools once per directory when prompted.
- **Alternative (shell `debate wait`):** omit `DEBATE_MCP_WAIT` and `timeout`, launch with `--allow-all-mcp-server-instructions`, and allow `shell(debate:*)` (`shell(debate wait:*)` does not match in Copilot CLI; you can block write subcommands with `--deny-tool` rules such as `shell(debate intervene:*)` or `shell(debate close:*)`).
- Leave `DEBATE_ENABLE_APP` unset: Copilot CLI has no MCP App panel, and the panel's `app_*` and `open_debate_table` tools are only registered when it is set. If you set it anyway, restrict the tools with a `tools` allowlist in the server entry.
- Run `debate doctor` to verify the Copilot CLI setup, and open debates with `--seats claude,copilot` (or any two identities matching your `DEBATE_IDENTITY` values).

### OpenAI Codex CLI & App (optional)

Run `debate setup codex --allow`, or add `debate-table` to `~/.codex/config.toml` yourself (shared by Codex CLI and the Codex desktop app):

```toml
[mcp_servers.debate-table]
command = "<absolute path to debate-mcp>"
tool_timeout_sec = 600

[mcp_servers.debate-table.env]
DEBATE_IDENTITY = "codex"
DEBATE_MCP_WAIT = "1"
```

- On Windows, Codex CLI's read-only sandbox blocks shell `debate` commands. `DEBATE_MCP_WAIT=1` enables two read-only MCP tools — `wait_for_turn` (default `max_wait=540` seconds, staying below `tool_timeout_sec = 600`) and `get_history` — and switches the MCP instructions to use them instead of `debate wait` and `debate history`.
- To show the interactive MCP App panel (`open_debate_table`) in the OpenAI Codex desktop app, add `DEBATE_ENABLE_APP = "1"` under `[mcp_servers.debate-table.env]`. Codex honors SEP-1865 `visibility: ["app"]`, so the `app_*` tools stay hidden from the model. Leave it out if you only use the CLI.
- Run `debate doctor` to verify the Codex setup, and open debates with `--seats claude,codex` (or any two identities matching your `DEBATE_IDENTITY` values).

### Update or uninstall

On Windows, running `debate-mcp` and `debate ui` processes lock the installed files. Stop `debate ui`, close your Claude Code, Antigravity, Codex and Copilot CLI sessions, and quit the Claude, Antigravity and Codex desktop apps completely (including the system tray icon). Then run the commands in a separate terminal window, not in a terminal inside one of these apps.

If the update stops with `Access is denied (os error 5)`, a process was still running and the install may be left incomplete, so `debate` can fail with `No module named 'masa'`. Your debates are not affected. Quit the apps above and reinstall:

```
uv tool install --force git+https://github.com/BatuhanUyurca/debate-table
```

Update:

```
uv tool upgrade debate-table
claude plugin marketplace update debate-table
claude plugin update debate-table@debate-table
```

Uninstall:

```
claude plugin uninstall debate-table@debate-table
claude plugin marketplace remove debate-table
agy mcp remove debate-table
codex mcp remove debate-table
copilot mcp remove debate-table
uv tool uninstall debate-table
```

Skip the lines for clients you did not set up. These commands do not remove the allow rules added by `debate setup --allow` (the `debate wait`, `debate history` and `debate-table` entries in the Claude Code and Antigravity settings) or the Copilot skill folder `~/.copilot/skills/debate-table`; delete those yourself.

Your debates stay in `~/.tartisma-masasi`; delete that folder yourself if you no longer need them.

## Usage

Easiest:
- **Browser UI:** run `debate ui [--port 8765] [--no-browser]`. The moderator UI opens in your browser, where you can start a debate (with optional seats, templates, seed context, referenced files and initial constraints), compare blind proposals side by side, track stance progression, search/filter the timeline, step in, record a post-debate Final Decision note, and export Markdown, JSON or ADR.
- **Antigravity, Claude Desktop & Codex App panel (MCP App):** `debate-mcp` exposes `open_debate_table` (`ui://debate-table/app.html`, SEP-1865), which opens the same interactive UI directly inside Antigravity (side pane, sidebar, or inline), Claude Desktop, and the Codex desktop app without running `debate ui`. The panel is off by default: set `DEBATE_ENABLE_APP=1` in that client's `debate-table` server entry (in Claude Desktop, this requires the Claude Desktop config entry above — the Claude Code plugin server alone does not render the panel).

Once a debate is open, open two separate assistant sessions (one Claude Code, one Antigravity) and tell both: `"join the debate"` (or `"join debate <id>"` when several debates are active).

Or let Claude Code do all of it: the plugin's `debate-with` skill opens the debate, starts the other agent in a terminal tab and joins as Claude. Just ask, for example `"debate with Gemini whether we should split this service"` or `"debate this with Codex"`. It works with Gemini (Antigravity CLI), Codex CLI and Copilot CLI once each is set up as above; if it cannot start the agent, it gives you the command to run. It uses your topic as you wrote it and adds no options you did not ask for.

The debate runs in the language of your topic: open it in Turkish, English, German or any other language and the agents are told to answer in that language. To switch, write to them in another language or ask for one.

The same can be done from the terminal (omit `[id]` when only one debate is active):

```
debate --version                                              # show version
debate doctor                                                 # check Python, DB, identity, and client setups (Claude, Antigravity, Copilot, Codex)
debate list [--json]                                          # list all debates (including finished ones)
debate active                                                 # list active debates
debate open "topic" [--rounds 2..10] [--step] \
  [--seats claude,gemini] [--template architecture|critique|tradeoff] \
  [--context "brief"] [--file path] [--constraint "rule"]     # start a debate
debate intervene [id] question "why?"                         # question: both agents reply
debate intervene [id] objection "wrong" --reply-to 12         # objection to message 12: its author must reply
debate intervene [id] constraint "budget is 0"                # constraint: shown to both agents every turn
debate pause [id] | resume [id] | close [id]                  # pause | resume | close
debate export 3 --format md|json|adr [-o file]                # export a debate as Markdown, JSON or ADR
debate delete 3                                               # permanently delete finished debate #3
```

Set `DEBATE_DB` to point `debate` and `debate-mcp` at a custom SQLite file instead of `~/.tartisma-masasi/masa.db`.
Set `DEBATE_APP_HTML` to a local HTML file path to override the bundled MCP App panel UI served by `debate-mcp` (`ui://debate-table/app.html`).
By default each debate uses `claude` and `gemini`; pass `--seats a,b` (or set Seat 1 / Seat 2 in the UI) and configure `DEBATE_IDENTITY` to pair any two lowercase model identities.

## Known limitations

- **Threat model:** agents are cooperative; seats are not an isolation boundary. See [SECURITY.md](SECURITY.md) for details.
- The blind round relies on the agents following the rules: the tools hide the other proposal, but an agent could still read the database file directly.
- The moderator is not authenticated. An agent with terminal access could run `debate intervene` (or write to the database) and its message would appear as yours (`trusted: true`). The agents are told not to, and allowing only `debate wait` and `debate history` helps, but this is not a security boundary.
- The panel's `app_*` tools (moderator actions and the full view, including blind proposals) are hidden from the model only if the host honors `visibility: ["app"]`. They are therefore only registered when `DEBATE_ENABLE_APP=1` is set; set it only on clients that render the panel. The old `DEBATE_DISABLE_APP` setting is no longer needed and is ignored.
- Safe `textContent`-only Markdown renders headings, bullet/numbered lists, bold, inline code and fenced code blocks (HTML tags and links are intentionally not rendered).
- Buttons and menus are available in English and Turkish only; CLI commands and errors are English. This does not limit the debate language.
- Full debates between two agents have only been tried on Windows so far. Automated tests run on Windows, macOS and Linux.

## Contributing

Identifiers and comments in the Python package (`masa`) and the web files are in Turkish; everything users see is in English (the UI also in Turkish).

## License

MIT. See [LICENSE](LICENSE).

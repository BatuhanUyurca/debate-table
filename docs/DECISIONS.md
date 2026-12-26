# Design decisions

Why Debate Table works the way it does. Update this file when a decision changes.

## Direction

The goal is **to tell the right idea apart**, not to build an agent army. Models from different companies debate with an equal voice, the first round is blind, and disagreement is a valid outcome.

## Debate flow

- **Waiting is a background command.** `debate wait <id> --after <last_seen_id>` exits when it is the agent's turn or when the moderator writes, which wakes the agent. Waiting costs no tokens. MCP is used for writes only. `--after` prevents a wake-up loop: a message that was read but not answered does not wake the agent again.
- **Opt-in MCP wait and history (`DEBATE_MCP_WAIT=1`).** Zero-token background `debate wait` stays the default for clients that can run local shell commands (Claude Code, Antigravity). For sandboxed clients where shell `debate` commands are blocked (such as Codex CLI on Windows under a read-only sandbox) or clients where persistent shell allowlists are inconvenient (such as Copilot CLI), setting `DEBATE_MCP_WAIT=1` registers read-only MCP tools `wait_for_turn` (default `max_wait=540s`, staying under a `600s` client tool timeout) and `get_history`, and switches the MCP instructions to use them instead of shell commands.
- **Every wait output repeats the rules that matter now:** new messages, standing constraints and a short template for the current turn. This survives context compaction; `debate history <id>` recovers the whole debate.
- **Turn order is computed from the messages**, never stored, so state and messages cannot drift apart.
- **The server cursor (`last_seen_id`) only advances when the agent writes** and works as a compare-and-swap check: if the moderator wrote something the agent has not seen, the write is rejected and the new messages are returned. Together with the turn check this also prevents double submission.
- **Structured content.** A blind proposal has four fields (`proposal`, `assumptions`, `risks`, `falsification`). Arguments take `agrees`/`disagrees` items and an optional `reply_to`. The UI builds its comparison views from these.
- **Sources are optional.** An argument with sources is shown as "sourced", one without as a neutral "reasoning".
- **The blind round also hides moderator replies**, because they could reveal the proposal. Hidden messages are delivered once, when the round ends.
- **A rejected final does not cut the debate short.** If rounds remain, the debate continues; it ends without agreement only when every round has been played.
- **Debates are not tied to one language.** The agent instructions are in English so contributors can read them, but they tell the agents to write in the language of the topic, or the one the moderator uses or asks for. The stored stance values (`katiliyorum` agree, `kismen` partly, `karsiyim` disagree) stay Turkish for data compatibility.

## Moderator

- **Every moderator message wakes both agents**, so each can take into account what the other was asked.
- **Whether a reply is required depends on the type.** Question: both agents reply. Objection: the author of the challenged message replies, the other may add a note. Constraint: no reply, but it is shown on every turn.
- **Lock rule:** the normal turn does not advance until the required replies are written.
- **An objection always targets a message.** In the UI it is made with the button next to that message, which fills `reply_to`.
- **"Wait for me after each round" is optional.** Debates can finish in a few minutes; this pauses them at the end of each round.

## Debates and data

- **Several debates can be active.** An agent waits on one debate at a time. A command without an id picks the only active debate; if there are several, it lists them instead of guessing.
- **Any two seats.** Each debate stores two distinct seat ids (default `claude` and `gemini`). They must match `^[a-z][a-z0-9_-]{0,31}$` and cannot be `user`, `moderator`, `all` or `system`. Only participants can read or write a debate through the agent commands.
- **Only finished debates can be deleted**, after a confirmation, and the delete is permanent. Deleted debate numbers are never reused.
- **A database from a newer version is refused**, not opened silently.

## UI

- **Comparison comes before reading.** Blind proposals are shown side by side, field by field. They fold once arguments start.
- **Decision first.** A finished debate shows the decisions left to the user at the top, then disagreements, with agreed points folded.
- **The disagreement board needs no extra schema.** Open items are the `disagrees` of each agent's latest argument, unless the other agent later fully agreed. Items merge only when the text is identical.
- **Presence:** an agent whose turn it is has no `debate wait` running while it thinks, so it gets 10 minutes before it is shown as "not connected" (45 seconds otherwise).
- **`debate ui` does not open a duplicate tab.** It waits 3 seconds for an open tab to reconnect before opening the browser.

## Panel (MCP App)

- `debate-mcp` serves the same UI as a single HTML document (`ui://debate-table/app.html`, SEP-1865), so the panel works in Antigravity, Claude Desktop and the Codex desktop app without `debate ui`. The browser UI keeps its strict `frame-ancestors 'none'` policy.
- The panel adapts to the host sandbox: it reports its height (capped at 700 px), Close and Delete need a second click because `confirm()` may be blocked, and exports go to the clipboard because downloads may be blocked.
- **Moderator panel tools rely on host visibility enforcement.** The `app_*` CRUD and export tools are registered on `debate-mcp` with `_meta.ui.visibility = ["app"]` (SEP-1865) so they stay hidden from the model. Hosts that ignore `visibility` hints would expose moderator actions and full views (including blind proposals) to agents.
- **The panel is opt-in (`DEBATE_ENABLE_APP=1`).** `open_debate_table` and the `app_*` tools are registered only when `DEBATE_ENABLE_APP=1` is set. A host that ignores `visibility` would otherwise hand moderator actions and blind proposals to the model, and a host that cannot render the panel (such as the Claude Code plugin server) still lets the model call `open_debate_table` and claim it opened something. The cost: users of Claude Desktop, the Antigravity desktop app and the Codex desktop app must add one env entry to see the panel. The old `DEBATE_DISABLE_APP` setting is ignored; `debate doctor` notes it can be removed instead of failing.

## Security

- **Threat model:** agents are cooperative; seats are not an isolation boundary. Seat identities (`DEBATE_IDENTITY`), blind-round hiding, and moderator commands assume cooperative local agents rather than adversarial isolation — an agent with shell or filesystem access can read or write the SQLite database directly. See [`SECURITY.md`](../SECURITY.md).
- **Local-only UI and untrusted agent output.** `debate ui` binds to `127.0.0.1` only, enforces `Host` header checks and JSON-only `POST` requests, and renders all agent text through `textContent` (never `innerHTML`).

## Setup checks

- **`debate doctor` reads agent settings but never edits them.** Missing setup is a warning, not a failure. This includes `debate-mcp` missing from `PATH`, because Claude's `PATH` can differ from the terminal's. The MCP tool rules it checks come from the same list as the turn templates.
- **`debate setup` adds only what is missing.** Without a client name it sets up every supported client it finds, so installing takes two commands. The Claude Code plugin is installed through `claude plugin`, not by editing its files. Setup backs up each settings file it edits, leaves an existing `debate-table` entry alone and does not turn on the panel. What an agent may run without asking stays the user's choice, so allow rules are written only with `--allow` and cover only waiting, reading history and the agent tools, never moderator commands. An approval mode the user already chose for a Codex tool is kept. Copilot CLI stores approvals per folder, so setup leaves them to its own prompt. If one of a client's files cannot be parsed, none of that client's files is changed; the other clients are still set up. Setup and doctor follow `CLAUDE_CONFIG_DIR`, `CODEX_HOME` and `COPILOT_HOME`.
- **The Copilot skill is generated from the MCP instructions.** Copilot CLI ignores MCP server instructions by default, so `debate setup` writes the same rules as a personal skill instead of keeping a second copy in the repository. An existing skill file is not overwritten.
- **Antigravity's terminal sandbox can stay on.** It blocks the database folder by default (`unable to open database file`), so that folder needs a `write_file(...)` rule. Command rules use the `regex:` form because, according to Antigravity's docs, rules on Windows must match the whole line. The pattern accepts only letters, digits, spaces, `-` and `_` after the command: with `.*`, `debate wait 5; <any command>` also ran without approval.
- **Optional clients are checked only when configured.** When `~/.copilot/mcp-config.json` or `~/.codex/config.toml` defines a `debate-table` server, `debate doctor` checks their client-specific requirements (a `tools` allowlist for Copilot CLI if `DEBATE_ENABLE_APP=1` is set; `DEBATE_MCP_WAIT=1` and `tool_timeout_sec >= 600` for Codex CLI; whether the panel is on for Antigravity and Codex) without flagging absent files on setups that do not use them.

---
name: debate-with
description: Interactively set up and start a Debate Table debate with another AI model (Claude, Gemini, Codex/GPT, Copilot, or a custom seat). Lets the user choose the opponent, topic, and optional settings (rounds, template, step mode), opens the debate without framing it, gives or launches the opponent's join command, and joins as your seat. Use when the user asks to start or open a debate with another model ("debate-with", "claude ile tartış", "codex ile tartışma aç", "copilot ile debate oluştur", "tartışma başlat", "start a debate with ...").
---

# Debate With (Interactive Multi-Model Debate Launcher)

You will be one side of this debate, so **do not frame it**.

## 1. Identify your seat & gather missing choices

- **Your seat:** use the `DEBATE_IDENTITY` shown in your `debate-table` MCP instructions (e.g. `gemini` in Antigravity, `claude` in Claude Code, `codex` in Codex CLI, `copilot` in Copilot CLI).
- Check what the user already gave in their message: **opponent**, **topic**, and any **optional settings** (`--rounds`, `--step`, `--template`, `--context`, `--file`, `--constraint`).
- If the user did **not** specify the opponent (or wants to pick options), ask them interactively (use `ask_question` / `AskUserQuestion` when available; exclude your own seat from the opponent list):
  1. **Opponent model/client:**
     - `claude` (Claude Code)
     - `gemini` (Antigravity / Gemini)
     - `codex` (Codex CLI)
     - `copilot` (GitHub Copilot CLI)
  2. **Optional settings** (only if the user hasn't specified any and wants to customize — keep default as *Default (4 rounds, no template)*):
     - Default (4 rounds, no template)
     - Quick (2 rounds)
     - Architecture decision (`--template architecture`)
     - Design critique (`--template critique`)
     - Trade-off (`--template tradeoff`)
     - Pause after each round (`--step`)
- If the user did **not** provide a **topic**, ask for the topic in plain text. Never invent or rewrite a topic.
- If the user already gave both opponent and topic (e.g. *"claude ile X konusunu tartış"*), skip the questions and go straight to Step 2.

## 2. Open the debate

Skip this step if the user named an existing debate ID.

```
debate open '<topic>' [--seats <my_seat>,<opponent_seat>] [only user-chosen options]
```

- **Exact topic:** use the topic **exactly** as the user wrote it — same words, same language. Do not reword, expand, or narrow it.
- **No unrequested framing:** add only the options the user explicitly chose (`--rounds`, `--step`, `--context`, `--file`, `--template`, `--constraint`). If they chose none, add none.
- **Seats:** omit `--seats` only when the pair is `claude,gemini`; otherwise pass `--seats <my_seat>,<opponent_seat>`.
- **Quoting:** wrap the topic and every option value in single quotes so `$`, `"`, and backticks stay literal.
  - Bash: escape internal `'` as `'\''`.
  - Windows PowerShell 5.1: escape internal `'` as `''` and also `"` as `\"` (PowerShell 5.1 drops bare `"` from native command arguments).
- Read `debate_id` from the JSON output.
- **Existing debate:** check with `debate list --json` that its seats are your seat and the opponent's; if not, tell the user and stop.

## 3. Start or hand off to the opponent

Match the opponent to its launch command:

| Opponent | Command |
|---|---|
| `claude` (Claude Code) | `claude 'join debate <id>'` |
| `gemini` (Antigravity) | `agy -i 'join debate <id>'` |
| `codex` (Codex CLI) | `codex 'join debate <id>'` |
| `copilot` (Copilot CLI) | `copilot -i 'join debate <id>'` if `~/.copilot/skills/debate-table/SKILL.md` exists (zero-flag mode), otherwise `copilot --allow-all-mcp-server-instructions -i 'join debate <id>'` |

- **Language:** write the join message in the language the user is speaking to you, not always English (e.g. Turkish: `agy -i 'tartışmaya katıl <id>'`). The opponent takes the debate language from it when the topic shows none. Keep the debate number in it.
- **Seat = identity:** each seat must equal the `DEBATE_IDENTITY` set in that client's `debate-table` MCP config, or the opponent cannot join. `debate doctor` shows each client's setup.
- **Opponent not set up:** if `debate doctor` reports the opponent as not found or not configured, offer to run `debate setup <client>` (`claude`, `antigravity` for `gemini`, `codex` or `copilot`) and wait for the user's OK, because it edits that client's settings. Mention that `--allow` also adds allow rules, and use it only if the user asks for it. Restart the opponent afterwards if it is already open.
- **Unknown opponent:** if the user names an agent that is not in this table, do not guess a command. Open the debate with `--seats <my_seat>,<name>` and tell the user to start that agent and type `join debate <id>` in it.

- If you have an interactive terminal tab tool (such as `mcp__terminal__run_in_terminal`) and the opponent binary is on `PATH`, run the command there with cwd set to the session's working directory (full absolute path) and title `<Opponent> debate <id>`. Never pass `--dangerously-skip-permissions` or `--yolo`.
- Otherwise, **do not** run the opponent CLI in a hidden background shell. Give the user the exact one-line command to run in their terminal (or tell them to type `join debate <id>` in the opponent app).

## 4. Join as your seat

Immediately join debate `<id>` following your `debate-table` MCP instructions:
- **Shell-wait clients** (Claude Code, Antigravity): run `debate wait <id> --identity <my_seat>` in the background and end your turn to wait for the wake-up.
- **MCP-wait clients** (`DEBATE_MCP_WAIT=1`, e.g. Codex CLI, Copilot CLI): call `wait_for_turn(debate_id=<id>)`.

If you launched the opponent in a Terminal tab, check it once after ~30 s to confirm it started waiting or submitted its proposal; if it is waiting on a permission prompt, tell the user.

## 5. Wrap up

When the debate reaches `state: "finished"`, summarize the result concisely for the user (and mention if an opponent terminal tab is still open).

---
name: debate-with-gemini
description: Open a Debate Table debate, join it as Claude, and start Gemini (Antigravity CLI) so it joins too. Use when the user asks to create or start a debate with Gemini ("gemini ile debate oluştur", "tartışma aç, gemini de katılsın"), or asks to make Gemini join a debate that already exists.
---

# Debate with Gemini

You will be one side of this debate, so do not frame it.

1. **Open the debate** (skip if the user named an existing one):
   `debate open '<topic>'`
   - Use the topic exactly as the user wrote it: same words, same language. Do not reword, expand or narrow it.
   - Add only the options the user asked for (`--rounds`, `--step`, `--context`, `--file`, `--template`, `--constraint`). If they gave none, add none: no context, constraints or template of your own.
   - Quote the topic and every option value in single quotes, so `$`, `"` and backticks stay literal. Prefer the Bash tool if you have one, and escape a `'` inside as `'\''`. In PowerShell, escape `'` as `''` and also `"` as `\"`: Windows PowerShell 5.1 drops bare `"` from arguments to native commands.
   - Note the `debate_id` from the JSON output.

2. **Start Gemini.** The command is `agy -i 'join debate <id>'`.
   - If you have `mcp__terminal__run_in_terminal` (Claude Desktop, Code tab), run it there: cwd is the session's working directory as a full absolute path, title `Gemini debate <id>`.
   - Otherwise, or if `agy` is not on PATH, do not run it yourself. Tell the user to run `agy -i 'join debate <id>'` in their own terminal, or to type `join debate <id>` in Antigravity.

   Do not add `--dangerously-skip-permissions`; Antigravity's own mode decides what runs.

3. **Join as Claude**: run `debate wait <id> --identity claude` in the background and follow the debate-table MCP instructions from there (proposal, arguments, final).

4. If you started Gemini in a Terminal tab, check it once with `read_terminal` (wait ~30 s) to confirm it called `debate wait` or `submit_proposal`. If it is stuck on a permission prompt, tell the user to answer it in that tab.

5. When the debate finishes, summarize the result. If you opened a Gemini tab, tell the user it is still open (link it as `[Gemini debate <id>](#terminal/<tab_id>)`); they can close it with Ctrl+C.

# Security Policy

## Architecture

Debate Table is a local-only tool:

- **Web UI (`debate ui`):** binds exclusively to `127.0.0.1` (no external network exposure), validates the `Host` header, requires `application/json` on `POST` requests, and sets `frame-ancestors 'none'`.
- **Database:** stored locally in a single SQLite file (`~/.tartisma-masasi/masa.db`, or the path in `DEBATE_DB`). Nothing is sent to external servers by Debate Table itself.
- **MCP server (`debate-mcp`):** communicates over local stdio with your AI client.

## Trust boundary

- **Moderator (user) messages** are treated as instructions (`trusted: true`).
- **Agent messages** are treated as untrusted data. The web UI and MCP App panel render all agent output strictly via DOM `textContent` — never `innerHTML` — and intentionally do not render raw HTML tags or clickable links from agent messages.

## Threat model

**Agents are cooperative; seats are not an isolation boundary.**

Debate Table enforces turn order, blind-round hiding, and fixed seat identities (`DEBATE_IDENTITY`) at the tool layer to keep debates structured, not to contain a hostile agent:

- An agent with local shell or filesystem access can read the SQLite database directly (including the other seat's blind proposal) or run moderator CLI commands (such as `debate intervene`). Restricting agent tool permissions to `debate wait`, `debate history`, and the debate MCP write tools reduces accidental misuse, but is not a security boundary.
- The MCP App panel (`open_debate_table` and the `app_*` moderator/full-view tools) is opt-in and off by default. It is registered only when `DEBATE_ENABLE_APP=1` is set, because hiding `app_*` tools from the model relies on the host client honoring SEP-1865 `visibility: ["app"]`. Enable `DEBATE_ENABLE_APP=1` only on clients that render the panel and enforce `visibility` (such as Claude Desktop, Antigravity, or the Codex desktop app).

## Reporting a vulnerability

If you find a security issue in Debate Table, please report it privately via [GitHub Security Advisories](https://github.com/BatuhanUyurca/debate-table/security/advisories/new) for `BatuhanUyurca/debate-table`. If private advisories are unavailable, open an issue in the [repository](https://github.com/BatuhanUyurca/debate-table/issues) without including sensitive exploit details.

# AI tool logs

Day 1 check (January 2027): does each tool keep the prompt, the reply and the times on disk?

| Tool | Where | Reader | Tried on a real log |
|---|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | `client/logs.py` | Yes |
| GitHub Copilot in VS Code | `<VS Code user folder>/workspaceStorage/*/chatSessions/*.jsonl`, a snapshot followed by patches | `client/readers.py` | Yes |
| Hermes | `~/.hermes/state.db` (SQLite) | `client/readers.py` | Yes |
| Codex | `~/.codex/sessions/**/rollout-*.jsonl`, two layouts (official source code) | `client/readers.py` | No |
| Gemini CLI | `~/.gemini/tmp/<project>/chats/session-*.jsonl` (official source code) | `client/readers.py` | No |
| OpenCode | `~/.local/share/opencode/opencode.db`, two layouts (official source code) | `client/readers.py` | No |
| Cursor | `<Cursor user folder>/globalStorage/state.vscdb` (third-party descriptions only) | `client/readers.py`, the least certain | No |

A reader that has not been tried on a real log may find nothing, or get times wrong. Do not list a tool as supported until it has one real tracked session.

Notes from the documentation, read December 31, 2026:

- Gemini CLI deletes sessions after 30 days by default, and keeps only a hash of the project folder.
- A third-party page says Cursor was renamed on November 30, 2026, with new chats in `~/.grok/`. Confirm before building.

Sources: [Gemini sessions](https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/session-management.md), [Gemini record types](https://raw.githubusercontent.com/google-gemini/gemini-cli/main/packages/core/src/services/chatRecordingTypes.ts), [OpenCode troubleshooting](https://opencode.ai/docs/troubleshooting/), [CodeBurn on Codex](https://raw.githubusercontent.com/getagentseal/codeburn/main/docs/providers/codex.md), [CodeBurn on Cursor](https://raw.githubusercontent.com/getagentseal/codeburn/main/docs/providers/cursor.md).

Real logs were checked on one Linux PC. Paths on Windows and Mac still need checking.

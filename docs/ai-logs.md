# AI tool logs

Day 1 check (January 2027): does each tool keep the prompt, the reply and the times on disk?

| Tool | Where | Prompt, reply, times | Reader |
|---|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | Yes | Built (`client/logs.py`) |
| GitHub Copilot in VS Code | `<VS Code user folder>/workspaceStorage/*/chatSessions/*.jsonl` | Yes: each request has `message`, `response`, `timestamp` and `responseTimestamp`. The file is a snapshot followed by patches | To build |
| Hermes | `~/.hermes/state.db` (SQLite) | Yes: `messages` has `role`, `content`, `timestamp`; `sessions` has `cwd` and `git_repo_root` | To build |
| Codex | `~/.codex/sessions/<year>/<month>/<day>/rollout-*.jsonl` (third-party source) | Likely; prompt and reply field names unconfirmed | To check with a real log |
| Gemini CLI | `~/.gemini/tmp/<project_hash>/chats/`, JSONL (official) | Yes: `type` `user` or `gemini`, `content`, `timestamp` (official source code) | To build |
| OpenCode | `~/.local/share/opencode/opencode.db` (official) | Field names not documented in what was read | To check with a real log |
| Cursor | `<Cursor user folder>/globalStorage/state.vscdb`, SQLite (third-party) | Unclear: one of its two stores has no per-message times | To check with a real log |

Notes from the documentation, read December 31, 2026:

- Gemini CLI deletes sessions after 30 days by default, and keeps only a hash of the project folder.
- A third-party page says Cursor was renamed on November 30, 2026, with new chats in `~/.grok/`. Confirm before building.

Sources: [Gemini sessions](https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/session-management.md), [Gemini record types](https://raw.githubusercontent.com/google-gemini/gemini-cli/main/packages/core/src/services/chatRecordingTypes.ts), [OpenCode troubleshooting](https://opencode.ai/docs/troubleshooting/), [CodeBurn on Codex](https://raw.githubusercontent.com/getagentseal/codeburn/main/docs/providers/codex.md), [CodeBurn on Cursor](https://raw.githubusercontent.com/getagentseal/codeburn/main/docs/providers/cursor.md).

For the first three tools, only file and field names were looked at, on one Linux PC. Paths on Windows and Mac still need checking.

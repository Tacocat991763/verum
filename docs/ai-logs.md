# AI tool logs

Day 1 check (January 2027): does each tool keep the prompt, the reply and the times on disk?

| Tool | Where | Prompt, reply, times | Reader |
|---|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | Yes | Built (`client/logs.py`) |
| GitHub Copilot in VS Code | `<VS Code user folder>/workspaceStorage/*/chatSessions/*.jsonl` | Yes: each request has `message`, `response`, `timestamp` and `responseTimestamp`. The file is a snapshot followed by patches | To build |
| Hermes | `~/.hermes/state.db` (SQLite) | Yes: `messages` has `role`, `content`, `timestamp`; `sessions` has `cwd` and `git_repo_root` | To build |
| Codex | | Not checked: not installed | |
| Gemini CLI | | Not checked: not installed | |
| OpenCode | | Not checked: not installed | |
| Cursor | | Not checked: not installed | |

Only file and field names were looked at, on one Linux PC. Paths on Windows and Mac still need checking.

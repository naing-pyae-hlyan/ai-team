# ai-team

Project-local orchestration for role-based AI workflows. Link this repository into a host project as `ai-team/`, keep per-project state in `ai-memory/`, and drive **analyze → plan → build → test** using the CLI and Cursor.

## Setup (host project)

From your application or library root (the folder you open in Cursor):

```bash
ln -s /absolute/path/to/ai-team ai-team
```

Optional: add `ai-memory/` to `.gitignore` unless you want team memory versioned.

Environment override:

- `AI_TEAM_PROJECT_ROOT` — absolute path to the host project root (must contain `ai-team/`).

## Roles and prompts

See **[AGENTS.md](AGENTS.md)** for the full agent roster, JSON shapes, and the recommended command sequence. Role prompts live under `prompts/*.md`.

## CLI

Always run from anywhere under the host project, or pass `--project-root`:

```bash
python3 ai-team/orchestrator/main.py <command>
```

Editable install (optional) adds the `ai-team` command:

```bash
pip install -e .
ai-team status
```

### Case 1 — Existing project

1. `python3 ai-team/orchestrator/main.py init --defaults` (or `init` and answer prompts).
2. `python3 ai-team/orchestrator/main.py run analyze` — open `ai-memory/outbox/analyst_prompt.md` in Cursor; run the analyst role; copy **JSON only** output.
3. `echo '<paste-json>' | python3 ai-team/orchestrator/main.py ingest analyst`
4. `python3 ai-team/orchestrator/main.py run plan` — use `manager_prompt.md`; paste manager JSON.
5. `echo '<paste-json>' | python3 ai-team/orchestrator/main.py ingest plan`
6. Loop: `python3 ai-team/orchestrator/main.py run next` → follow `ai-memory/outbox/<role>_prompt.md` → when finished, `python3 ai-team/orchestrator/main.py complete-task <id> --summary "..."`

After each **builder** task completes, a **tester** task may be auto-enqueued when `auto_enqueue_tester` is true in `ai-memory/context.json`.

### Case 2 — New project

Same entrypoint; prefer interactive init:

```bash
python3 ai-team/orchestrator/main.py init
```

Use `--defaults` for a non-interactive placeholder context, then follow the same sequence as Case 1.

### Commands

| Command | Purpose |
|--------|---------|
| `init [--defaults]` | Create `ai-memory/`, seed `context.json`, `log.json`, `tasks.json` |
| `status` | Show resolved project root, phase, next pending task |
| `run analyze` | Write `outbox/analyst_prompt.md` (+ `analyst_expected.json`) |
| `ingest analyst [-f file]` | Merge analyst JSON into `context.json` (stdin if no `-f`) |
| `run plan` | Write `outbox/manager_prompt.md` |
| `ingest plan [-f file]` | Load manager tasks into `tasks.json` |
| `run next` | Activate next pending task; write `outbox/<role>_prompt.md` |
| `complete-task <id> [--summary s]` | Mark task done; may enqueue tester after builder |

## Layout

- `prompts/` — role system prompts (analyst, manager, builder, tester, …).
- `orchestrator/` — Python CLI and composition logic.
- **Host project** `ai-memory/` — `context.json`, `log.json`, `tasks.json`, `outbox/`, `sessions/`.

## Developing this repo

The resolver looks for a directory **upward from cwd** that contains a child named `ai-team`. To run the CLI from inside this repository without a host symlink, use:

```bash
python3 orchestrator/main.py status --project-root /path/to/host/project
```

See `AGENTS.md` for Cursor agent instructions.

# ai-team

Project-local orchestration for role-based AI workflows. Link this repository into a host project as `ai-team/`, keep per-project state in `ai-memory/`, and drive **analyze → plan → build → test** using the CLI and Cursor.

## Easy workflow (recommended)

You mostly run **one** command and follow what it prints:

```bash
python3 ai-team/orchestrator/main.py init --defaults   # once per project
python3 ai-team/orchestrator/main.py continue           # or: go
```

`continue` / `go` does the next **automated** step (writes prompts into `ai-memory/outbox/`) and tells you the **only** manual step left (usually: save JSON to a fixed file, then `ingest … --from-outbox`, then `continue` again).

**Convention — save model JSON to fixed filenames** (so you never paste into stdin):

| Step | Save manager/analyst output to |
|------|----------------------------------|
| After analyst | `ai-memory/outbox/analyst_result.json` |
| After manager | `ai-memory/outbox/manager_result.json` |

Then:

```bash
python3 ai-team/orchestrator/main.py ingest analyst --from-outbox
python3 ai-team/orchestrator/main.py ingest plan --from-outbox
```

Shorter aliases: **`go`** = **`continue`**, **`done`** = **`complete-task`**.

Optional shell alias (even shorter):

```bash
alias at='python3 ai-team/orchestrator/main.py'
at continue
at ingest analyst --from-outbox
```

Override the hint string printed by `continue` (if your path differs): set **`AI_TEAM_CMD`** (e.g. `at` or `python3 /path/.../main.py`).

## Setup (host project)

From your application or library root (the folder you open in Cursor):

```bash
ln -s /absolute/path/to/ai-team ai-team
```

Optional: add `ai-memory/` to `.gitignore` unless you want team memory versioned.

### Cursor skill (invoke **ai-team** by name)

Open **project A** as the workspace in Cursor, then link the skill so the agent can follow `ai-team/prompts/` and `ai-memory/` without you typing long Python paths:

```bash
mkdir -p .cursor/skills
ln -s ai-team/.cursor/skills/ai-team .cursor/skills/ai-team
```

In chat, invoke the skill **ai-team** (or describe the same workflow). The skill tells the agent to use **`./ai-team/run …`** and the role prompts under **`ai-team/prompts/`**.

Shorter CLI (no `python3 ai-team/orchestrator/...`):

```bash
./ai-team/run init --defaults
./ai-team/run continue
```

Set `chmod +x ai-team/run` if needed (the repo marks it executable).

Environment overrides:

- `AI_TEAM_PROJECT_ROOT` — absolute path to the host project root (must contain `ai-team/`).
- `AI_TEAM_CMD` — optional; text shown in `continue` hints (default: `python3 ai-team/orchestrator/main.py`).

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

Prefer **`continue`** (see **Easy workflow**). Manual step-by-step equivalent:

1. `init --defaults` (or interactive `init`).
2. `run analyze` — or `continue` until it emits the analyst prompt.
3. `ingest analyst --from-outbox` (after saving JSON to `outbox/analyst_result.json`) or `-f` / stdin.
4. `run plan` — or `continue`.
5. `ingest plan --from-outbox` (after `outbox/manager_result.json`) or `-f` / stdin.
6. Repeat: `run next` (or `continue`) → work from `outbox/<role>_prompt.md` → `done <id>` (alias for `complete-task`) → `continue` until idle.

After each **builder** task completes, a **tester** task may be auto-enqueued when `auto_enqueue_tester` is true in `ai-memory/context.json`.

### Case 2 — New project

Same entrypoint; prefer interactive init:

```bash
python3 ai-team/orchestrator/main.py init
```

Use `--defaults` for a non-interactive placeholder context, then follow the same sequence as Case 1.

### After `init` — why are `outbox/` and `sessions/` empty?

That is **normal**. `init` only creates the memory files and empty folders:

- **`outbox/`** — filled when you run **`run analyze`**, **`run plan`**, or **`run next`**. Each command writes the next prompt (e.g. `analyst_prompt.md`) for you or the AI to execute.
- **`sessions/`** — reserved for optional per-run logs or exports; nothing writes there in v1 unless you add tooling. It can stay empty.

**What to run next** (in order):

1. **`python3 ai-team/orchestrator/main.py status`** — confirm project root, `last_phase`, and that there is no pending task yet.
2. **`python3 ai-team/orchestrator/main.py run analyze`** — this creates `ai-memory/outbox/analyst_prompt.md` (and `analyst_expected.json`). Open the prompt in Cursor, run the **analyst** role, then pipe the JSON output into **`ingest analyst`**.
3. Continue the pipeline: **`run plan`** → **`ingest plan`** → **`run next`** → do the work described in `outbox/<role>_prompt.md` → **`complete-task <id>`** → repeat **`run next`** until there are no pending tasks.

Until step 2, **`outbox/` will stay empty** — you have not asked the orchestrator to emit a phase prompt yet.

### `ingest` feels slow or stuck

The ingest commands read **standard input** unless you pass **`-f`**. In a terminal, `sys.stdin.read()` waits until you send **end-of-file** after pasting JSON:

- **macOS / Linux:** **Ctrl+D** (after the closing `}` of your JSON).
- **Windows cmd:** **Ctrl+Z**, then **Enter**.

If you paste but never send EOF, the process will wait forever (it is not computing—just blocking on input).

**Recommended:** save the model output to a file, then:

```bash
python3 ai-team/orchestrator/main.py ingest analyst -f ./analyst-output.json
python3 ai-team/orchestrator/main.py ingest plan -f ./manager-output.json
```

You can also save under `ai-memory/outbox/` (e.g. `analyst-output.json`) and point `-f` at that path.

### Commands

| Command | Purpose |
|--------|---------|
| `init [--defaults]` | Create `ai-memory/`, seed `context.json`, `log.json`, `tasks.json` |
| `continue` / `go` | One step forward: emit next prompt + print what you do next |
| `status` | Show resolved project root, phase, next pending task |
| `run analyze` | Write `outbox/analyst_prompt.md` (+ `analyst_expected.json`) |
| `ingest analyst [-f file \| --from-outbox]` | Merge analyst JSON into `context` |
| `run plan` | Write `outbox/manager_prompt.md` |
| `ingest plan [-f file \| --from-outbox]` | Load manager tasks into `tasks.json` |
| `run next` | Activate next pending task; write `outbox/<role>_prompt.md` |
| `complete-task` / `done <id>` | Mark task done; may enqueue tester after builder |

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

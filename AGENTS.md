# AGENTS — ai-team orchestration

## Team roster (roles)

Each role maps to `ai-team/prompts/<role>.md`. The orchestrator emits **`ai-memory/outbox/<role>_prompt.md`** when that task is active.

| Role | Prompt file | Purpose | Output |
|------|-------------|---------|--------|
| **Analyst** | `analyst.md` | Architecture, modules, issues, suggestions | JSON: `architecture`, `modules`, `issues`, `suggestions` |
| **Manager** | `manager.md` | Task breakdown from analyst + context | JSON: `{ "tasks": [...] }` — **not** a queued worker role |
| **Builder** | `builder.md` | Implement / fix / refactor in repo | JSON: `status`, `files_changed`, `summary`, `notes` |
| **Tester** | `tester.md` | Validation, pass/fail, issues | JSON: `verdict`, `summary`, `issues`, `suggested_checks` |
| **Designer** | `designer.md` | UX flows and UI changes | JSON: `flows`, `ui_changes`, `open_questions` |
| **Documentor** | `documentor.md` | Decisions, changelog, doc updates | JSON: `decisions`, `changelog_entries`, `doc_updates` |
| **Marketing** | `marketing.md` | Users, positioning, messages | JSON: `target_users`, `value_proposition`, `key_messages`, etc. |

Queued tasks may use only these **`role` values**: `analyst`, `builder`, `tester`, `designer`, `documentor`, `marketing`. Do not queue `manager`.

## Cursor skill

To invoke this workflow by skill name **ai-team** in Cursor, symlink the bundled skill into the **workspace root** (project A): see **README → Cursor skill**. The skill instructs the agent to use `./ai-team/run` and `ai-team/prompts/*.md`.

## When the user connects ai-team

1. Confirm the host project has `ai-team/` at its root (symlink or directory).
2. Run **`python3 ai-team/orchestrator/main.py status`** (or set `AI_TEAM_PROJECT_ROOT` / `--project-root`).
3. Treat **`ai-memory/outbox/*.md`** as the active instruction for the **current** role. Do not skip phases: **ingest analyst** before `run plan`; **ingest plan** before `run next`.
4. For **`ingest analyst`** / **`ingest plan`**, output **valid JSON only**. Prefer saving to **`ai-memory/outbox/analyst_result.json`** / **`manager_result.json`**, then **`ingest analyst --from-outbox`** / **`ingest plan --from-outbox`** (no stdin hang). **`continue`** / **`go`** advances the pipeline and prints the next step.
5. Never store secrets, API keys, or credentials in `ai-memory/`.

## Command sequence (simple)

**Initialize (once):**

```bash
python3 ai-team/orchestrator/main.py init --defaults
```

**Then loop:** run **`continue`** (alias **`go`**), do the one manual step it prints (often: save JSON to `analyst_result.json` or `manager_result.json`, then **`ingest … --from-outbox`**), and **`continue`** again. For each worker task: implement from `outbox/<role>_prompt.md`, then **`done <task_id>`** (alias for **`complete-task`**), then **`continue`**.

**Low-level pipeline** (same flow, more commands): `run analyze` → `ingest analyst` → `run plan` → `ingest plan` → `run next` → … → `complete-task`.

After a **builder** task completes, a **tester** task may be auto-enqueued (`auto_enqueue_tester` in `ai-memory/context.json`).

## နောက်တစ်ဆင့် (ဘာလုပ်ရမလဲ)

1. Host project root မှာ `ln -s /path/to/ai-team ai-team` ချိတ်ပါ။
2. `python3 ai-team/orchestrator/main.py init --defaults` နဲ့ `ai-memory/` ထဲမှာ context စတင်ပါ။
3. **`continue`** (သို့ **`go`**) ကို ထပ်ခါထပ်ခါ လုပ်ပါ — ပြောပြတဲ့ အဆင့်တစ်ခုချင်းစီ (JSON သိမ်းပြီး **`ingest … --from-outbox`**) လိုက်လုပ်ပါ။
4. `run next` ပေးတဲ့ role prompt အတိုင်း အလုပ်လုပ်ပြီး `complete-task` နဲ့ အဆင့်ပြီးကြောင်း မှတ်ပါ။

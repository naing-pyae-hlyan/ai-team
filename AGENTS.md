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

## When the user connects ai-team

1. Confirm the host project has `ai-team/` at its root (symlink or directory).
2. Run **`python3 ai-team/orchestrator/main.py status`** (or set `AI_TEAM_PROJECT_ROOT` / `--project-root`).
3. Treat **`ai-memory/outbox/*.md`** as the active instruction for the **current** role. Do not skip phases: **ingest analyst** before `run plan`; **ingest plan** before `run next`.
4. For **`ingest analyst`** / **`ingest plan`**, the model must return **valid JSON only** (see outbox `*_expected.json` hints where present).
5. Never store secrets, API keys, or credentials in `ai-memory/`.

## Command sequence

**Initialize:**

```bash
python3 ai-team/orchestrator/main.py init --defaults
```

**Pipeline:**

```bash
python3 ai-team/orchestrator/main.py run analyze
# Run analyst using analyst_prompt.md → pipe JSON:
python3 ai-team/orchestrator/main.py ingest analyst
python3 ai-team/orchestrator/main.py run plan
# Run manager using manager_prompt.md → pipe JSON:
python3 ai-team/orchestrator/main.py ingest plan
python3 ai-team/orchestrator/main.py run next
# Repeat run next, do the work for <role>_prompt.md, then:
python3 ai-team/orchestrator/main.py complete-task <task_id> --summary "..."
```

After a **builder** task completes, a **tester** task may be auto-enqueued (`auto_enqueue_tester` in `ai-memory/context.json`).

## နောက်တစ်ဆင့် (ဘာလုပ်ရမလဲ)

1. Host project root မှာ `ln -s /path/to/ai-team ai-team` ချိတ်ပါ။
2. `python3 ai-team/orchestrator/main.py init --defaults` နဲ့ `ai-memory/` ထဲမှာ context စတင်ပါ။
3. အထက်ပါ pipeline အတိုင်း **analyze → ingest → plan → ingest → next** လုပ်ပါ။
4. `run next` ပေးတဲ့ role prompt အတိုင်း အလုပ်လုပ်ပြီး `complete-task` နဲ့ အဆင့်ပြီးကြောင်း မှတ်ပါ။

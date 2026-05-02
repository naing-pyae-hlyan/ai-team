---
name: ai-team
description: >-
  Orchestrates phased AI work (analyst → manager → builder/tester roles) using
  the host project’s symlinked ai-team/ prompts and ai-memory/. Use when the
  user invokes this skill by name (ai-team) or asks to run the ai-team workflow,
  linked team roles, or project-local orchestration with ai-memory.
disable-model-invocation: true
---

# ai-team (project-local orchestration)

## Preconditions

- The **workspace root** (the opened project, e.g. project A) must contain **`ai-team/`** as a symlink or folder pointing at the ai-team repository: `ln -s /path/to/ai-team ai-team`.
- State lives only in **`ai-memory/`** at the workspace root (sibling of `ai-team/`). Never store secrets there.

## Your job when this skill is active

1. **Treat `ai-team/prompts/*.md` as the source of truth** for role behavior and JSON shapes. For the current step, read the matching file (e.g. `analyst.md`, `manager.md`, `builder.md`, `tester.md`).
2. **Stay in sync with disk**: check `ai-memory/context.json`, `ai-memory/tasks.json`, and **`ai-memory/outbox/*.md`** for what phase the user is in. Prefer the latest `*_prompt.md` the orchestrator emitted.
3. **Advance the pipeline with the CLI** (run these from the **workspace root** so path resolution finds `ai-team/`). Use the short wrapper when present:
   - `./ai-team/run …` **or** `python3 ai-team/orchestrator/main.py …`
4. **Typical flow** (after user ran `init` once):
   - `./ai-team/run continue` (alias: `go`) — runs the next automated step and prints the only manual follow-up.
   - User saves model JSON to **`ai-memory/outbox/analyst_result.json`** or **`manager_result.json`**, then:
     - `./ai-team/run ingest analyst --from-outbox` / `ingest plan --from-outbox`
   - Then `./ai-team/run continue` again.
   - For worker tasks: follow **`ai-memory/outbox/<role>_prompt.md`**, then `./ai-team/run done <task_id> --summary "…"` and `continue`.
5. **Output formats**: When acting as analyst/manager/builder/etc., produce **valid JSON only** where the prompt requires it (see each `prompts/*.md`).

## Commands reference (agent may run)

| Goal | Command |
|------|---------|
| Where we are | `./ai-team/run status` |
| Next step | `./ai-team/run continue` or `./ai-team/run go` |
| Ingest saved JSON | `./ai-team/run ingest analyst --from-outbox` / `ingest plan --from-outbox` |
| Finish task | `./ai-team/run done <id> --summary "…"` |

If `./ai-team/run` is missing, use `python3 ai-team/orchestrator/main.py` with the same arguments.

## Installing this skill in project A

Cursor loads skills from **the workspace root**, not from inside `ai-team/` only. From project A root (where `ai-team/` is already symlinked):

```bash
mkdir -p .cursor/skills
ln -s ai-team/.cursor/skills/ai-team .cursor/skills/ai-team
```

Alternatively copy `ai-team/.cursor/skills/ai-team/` into `.cursor/skills/`. Then invoke the skill by name **ai-team** in Cursor.

## More detail

- Full roster and JSON fields: **`AGENTS.md`** in the ai-team repo (also under `ai-team/AGENTS.md` in the workspace).
- User-facing setup: **`ai-team/README.md`**.

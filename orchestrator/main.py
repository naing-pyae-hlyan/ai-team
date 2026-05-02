"""CLI entry: python3 ai-team/orchestrator/main.py ..."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from orchestrator import memory
from orchestrator import phases
from orchestrator import prompts_compose
from orchestrator import scan
from orchestrator.paths import outbox_dir, resolve_project_root

OUTBOX_ANALYST_RESULT = "analyst_result.json"
OUTBOX_MANAGER_RESULT = "manager_result.json"


def _run_hint() -> str:
    """Short string to re-invoke this CLI (for printed instructions)."""
    override = os.environ.get("AI_TEAM_CMD")
    if override:
        return override
    if Path(sys.argv[0]).name == "ai-team":
        return "ai-team"
    # Stable hint for symlinked host projects (avoids unittest/pytest argv noise).
    return "python3 ai-team/orchestrator/main.py"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ai-team",
        description="Project-local orchestration: ai-memory, prompts, phased tasks.",
    )
    p.add_argument(
        "--project-root",
        metavar="DIR",
        help="Host project root (must contain ai-team/). Overrides AI_TEAM_PROJECT_ROOT.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("init", help="Create ai-memory/ and seed context (interactive or defaults)")
    sp.add_argument(
        "--defaults",
        action="store_true",
        help="Non-interactive: use placeholder context",
    )
    sp.add_argument(
        "--non-interactive",
        action="store_true",
        help="Same as --defaults",
    )

    sub.add_parser("status", help="Show resolved paths and next pending task")

    sub.add_parser(
        "continue",
        aliases=["go"],
        help="Advance one automated step (emit prompt); prints the only manual step left",
    )

    runp = sub.add_parser("run", help="Emit outbox prompts for a phase")
    run_sub = runp.add_subparsers(dest="run_cmd", required=True)
    run_sub.add_parser("analyze", help="Write analyst prompt + tree summary")
    run_sub.add_parser("plan", help="Write manager prompt from analyst output")
    run_sub.add_parser("next", help="Pick next pending task and emit role prompt")

    ing = sub.add_parser("ingest", help="Parse role JSON from file or stdin into ai-memory")
    ing_sub = ing.add_subparsers(dest="ingest_cmd", required=True)
    ia = ing_sub.add_parser("analyst", help="Merge analyst JSON into context")
    iax = ia.add_mutually_exclusive_group(required=False)
    iax.add_argument(
        "--file",
        "-f",
        metavar="PATH",
        help="Read JSON from file (recommended). Use - for stdin.",
    )
    iax.add_argument(
        "--from-outbox",
        action="store_true",
        help=f"Read ai-memory/outbox/{OUTBOX_ANALYST_RESULT} (save Cursor output there first)",
    )
    ip = ing_sub.add_parser("plan", help="Replace tasks from manager JSON")
    ipx = ip.add_mutually_exclusive_group(required=False)
    ipx.add_argument(
        "--file",
        "-f",
        metavar="PATH",
        help="Read JSON from file (recommended). Use - for stdin.",
    )
    ipx.add_argument(
        "--from-outbox",
        action="store_true",
        help=f"Read ai-memory/outbox/{OUTBOX_MANAGER_RESULT}",
    )

    ct = sub.add_parser(
        "complete-task",
        aliases=["done"],
        help="Mark a task done and optionally enqueue tester",
    )
    ct.add_argument("task_id", help="Task id from tasks.json")
    ct.add_argument(
        "--summary",
        default="",
        help="Short summary for log",
    )

    return p


def _read_ingest_payload(
    args: argparse.Namespace,
    project_root: Path,
    *,
    outbox_filename: str,
) -> str:
    if getattr(args, "from_outbox", False):
        path = memory.ai_memory_dir(project_root) / "outbox" / outbox_filename
        if not path.is_file():
            raise FileNotFoundError(
                f"Missing {path} — save the model JSON there, or use -f / stdin."
            )
        return path.read_text(encoding="utf-8")
    path_arg = getattr(args, "file", None)
    if path_arg:
        if str(path_arg) in ("-", "/dev/stdin"):
            return sys.stdin.read()
        return Path(path_arg).expanduser().read_text(encoding="utf-8")
    # Stdin with no pipe: blocks until EOF — users often think the CLI "hangs".
    if sys.stdin.isatty():
        print(
            "Reading JSON from stdin. Paste your JSON, then send end-of-file:\n"
            "  • macOS / Linux / most Unix: Ctrl+D\n"
            "  • Windows (cmd.exe): Ctrl+Z then Enter\n"
            "  • Or: ingest … --from-outbox   (see README)\n"
            "  • Or: ingest … -f path/to/result.json\n",
            file=sys.stderr,
        )
    return sys.stdin.read()


def cmd_init(args: argparse.Namespace, project_root: Path) -> int:
    use_defaults = args.defaults or args.non_interactive
    memory.ensure_ai_memory(project_root)
    ctx = memory.load_context(project_root)

    if use_defaults:
        ctx["project_name"] = ctx.get("project_name") or project_root.name
        ctx["goals"] = ctx.get("goals") or "Describe goals in context.json"
        ctx["stack_hints"] = ctx.get("stack_hints") or []
        ctx["constraints"] = ctx.get("constraints") or ""
        ctx["last_phase"] = "init"
    else:
        print("ai-team init (minimal questions). Press Enter to keep existing/default.\n")
        pn = input(f"Project name [{ctx.get('project_name') or project_root.name}]: ").strip()
        ctx["project_name"] = pn or ctx.get("project_name") or project_root.name
        goals = input(f"Goals [{ctx.get('goals', '')}]: ").strip()
        ctx["goals"] = goals or ctx.get("goals") or ""
        stack = input("Stack hints (comma-separated, optional): ").strip()
        ctx["stack_hints"] = [s.strip() for s in stack.split(",") if s.strip()] if stack else (
            ctx.get("stack_hints") or []
        )
        cons = input(f"Constraints [{ctx.get('constraints', '')}]: ").strip()
        ctx["constraints"] = cons or ctx.get("constraints", "")
        ctx["last_phase"] = "init"

    memory.save_context(project_root, ctx)
    memory.append_log(
        project_root,
        phase="init",
        action="init",
        summary=f"Initialized ai-memory for {ctx['project_name']}",
    )
    print(f"OK: ai-memory ready at {memory.ai_memory_dir(project_root)}")
    return 0


def cmd_status(project_root: Path) -> int:
    mem = memory.ensure_ai_memory(project_root)
    ctx = memory.load_context(project_root)
    doc = memory.load_tasks(project_root)
    pending = phases.first_pending_task(doc)
    print(f"project_root:   {project_root}")
    print(f"ai-memory:      {mem}")
    print(f"outbox:         {outbox_dir(project_root)}")
    print(f"last_phase:     {ctx.get('last_phase')}")
    print(f"auto_enqueue_tester: {ctx.get('auto_enqueue_tester')}")
    if pending:
        print(f"next_pending:   {pending.get('id')} role={pending.get('role')} — {pending.get('description', '')[:120]}")
    else:
        print("next_pending:   (none)")
    return 0


def cmd_run_analyze(project_root: Path) -> int:
    memory.ensure_ai_memory(project_root)
    ctx = memory.load_context(project_root)
    ctx["last_phase"] = "analyze"
    memory.save_context(project_root, ctx)

    base = prompts_compose.load_prompt("analyst.md")
    tree = scan.scan_project_tree(project_root)
    block = prompts_compose.context_to_markdown(ctx)
    body = prompts_compose.compose_analyst_prompt(
        base_prompt=base,
        context_block=block,
        tree_summary=tree,
    )
    path = memory.write_outbox(project_root, "analyst_prompt.md", body)

    expected = {
        "description": "Analyst must return a single JSON object with keys: architecture (string), modules (array), issues (array), suggestions (array).",
        "example_keys": ["architecture", "modules", "issues", "suggestions"],
    }
    memory.write_outbox(
        project_root,
        "analyst_expected.json",
        json.dumps(expected, indent=2) + "\n",
    )
    memory.append_log(
        project_root,
        phase="analyze",
        action="emit_analyst_prompt",
        summary=str(path),
    )
    print(f"Wrote {path}")
    return 0


def cmd_ingest_analyst(args: argparse.Namespace, project_root: Path) -> int:
    memory.ensure_ai_memory(project_root)
    try:
        raw = _read_ingest_payload(
            args, project_root, outbox_filename=OUTBOX_ANALYST_RESULT
        ).strip()
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 2
    if not raw:
        print("No JSON input.", file=sys.stderr)
        return 2
    data = json.loads(raw)
    validated = phases.validate_analyst_json(data)
    ctx = memory.load_context(project_root)
    ctx["analyst"] = validated
    ctx["last_phase"] = "analyze_ingested"
    memory.save_context(project_root, ctx)
    memory.append_log(
        project_root,
        phase="analyze",
        action="ingest_analyst",
        summary="Merged analyst JSON into context",
    )
    print("OK: analyst output stored in context.json under 'analyst'")
    return 0


def cmd_run_plan(project_root: Path) -> int:
    memory.ensure_ai_memory(project_root)
    ctx = memory.load_context(project_root)
    if not ctx.get("analyst"):
        print("No analyst output in context. Run `ingest analyst` first.", file=sys.stderr)
        return 2
    ctx["last_phase"] = "plan"
    memory.save_context(project_root, ctx)

    base = prompts_compose.load_prompt("manager.md")
    block = prompts_compose.context_to_markdown(ctx)
    ab = prompts_compose.analyst_output_to_markdown(ctx.get("analyst"))
    body = prompts_compose.compose_manager_prompt(
        base_prompt=base,
        context_block=block,
        analyst_block=ab,
    )
    path = memory.write_outbox(project_root, "manager_prompt.md", body)
    memory.write_outbox(
        project_root,
        "manager_expected.json",
        json.dumps(
            {
                "description": "Manager must return JSON with a tasks array; each task has id, role, type, description.",
                "allowed_task_roles": sorted(phases.ALLOWED_TASK_ROLES),
                "shape": {"tasks": [{"id": "", "role": "", "type": "", "description": ""}]},
            },
            indent=2,
        )
        + "\n",
    )
    memory.append_log(
        project_root,
        phase="plan",
        action="emit_manager_prompt",
        summary=str(path),
    )
    print(f"Wrote {path}")
    return 0


def cmd_ingest_plan(args: argparse.Namespace, project_root: Path) -> int:
    memory.ensure_ai_memory(project_root)
    try:
        raw = _read_ingest_payload(
            args, project_root, outbox_filename=OUTBOX_MANAGER_RESULT
        ).strip()
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 2
    if not raw:
        print("No JSON input.", file=sys.stderr)
        return 2
    data = json.loads(raw)
    task_list = phases.validate_manager_tasks_json(data)
    memory.save_tasks(project_root, {"tasks": task_list})
    ctx = memory.load_context(project_root)
    ctx["last_phase"] = "plan_ingested"
    memory.save_context(project_root, ctx)
    memory.append_log(
        project_root,
        phase="plan",
        action="ingest_plan",
        summary=f"Loaded {len(task_list)} task(s)",
    )
    print(f"OK: {len(task_list)} task(s) stored in tasks.json")
    return 0


def cmd_run_next(project_root: Path) -> int:
    memory.ensure_ai_memory(project_root)
    doc = memory.load_tasks(project_root)
    task = phases.first_pending_task(doc)
    if not task:
        print("No pending tasks.")
        return 0

    tid = task["id"]
    role = (task.get("role") or "").lower()
    phases.mark_task_status(project_root, tid, "in_progress")
    ctx = memory.load_context(project_root)
    ctx["last_phase"] = "execute"
    memory.save_context(project_root, ctx)

    filename = phases.ROLE_PROMPT_FILES.get(role)
    if not filename:
        print(f"Unknown role '{role}'. Extend ROLE_PROMPT_FILES in phases.py.", file=sys.stderr)
        phases.mark_task_status(project_root, tid, "pending")
        return 2

    base = prompts_compose.load_prompt(filename)
    task_block = json.dumps(task, indent=2, ensure_ascii=False)
    snippet = prompts_compose.context_to_markdown(ctx)
    body = prompts_compose.compose_task_prompt(
        base_prompt=base,
        task_block=task_block,
        context_snippet=snippet,
    )
    out_name = f"{role}_prompt.md"
    path = memory.write_outbox(project_root, out_name, body)
    memory.append_log(
        project_root,
        phase="execute",
        action="emit_task_prompt",
        summary=f"{tid} {role} -> {path.name}",
    )
    print(f"Active task: {tid} ({role})")
    print(f"Wrote {path}")
    return 0


def cmd_complete_task(args: argparse.Namespace, project_root: Path) -> int:
    memory.ensure_ai_memory(project_root)
    doc = memory.load_tasks(project_root)
    t = phases.find_task_by_id(doc, args.task_id)
    if not t:
        print(f"Unknown task id: {args.task_id}", file=sys.stderr)
        return 2
    role = (t.get("role") or "").lower()
    phases.mark_task_status(project_root, args.task_id, "done")
    summary = args.summary or f"Completed task {args.task_id} ({role})"
    memory.append_log(
        project_root,
        phase="execute",
        action="complete_task",
        summary=summary,
    )
    if role == "builder":
        phases.maybe_enqueue_tester_after_builder(project_root, t)
    print(f"OK: task {args.task_id} marked done")
    return 0


def cmd_continue(project_root: Path) -> int:
    """
    One command to move the pipeline forward: emit the next automated artifact
    and print the single manual follow-up (ingest from outbox, or done + continue).
    """
    memory.ensure_ai_memory(project_root)
    ctx = memory.load_context(project_root)
    doc = memory.load_tasks(project_root)
    hint = _run_hint()

    for t in doc.get("tasks", []):
        if t.get("status") == "in_progress":
            print(
                f"A task is already in progress: {t.get('id')} ({t.get('role')}).\n"
                f"Finish it, then:\n"
                f"  {hint} done {t.get('id')} --summary \"…\"\n"
                f"  {hint} continue\n",
                file=sys.stderr,
            )
            return 0

    tasks_list = doc.get("tasks", [])
    if tasks_list and all(t.get("status") == "done" for t in tasks_list):
        print("All tasks are done. Run `status` for a recap.")
        return 0

    if not ctx.get("analyst"):
        print("→ Emitting analyst prompt …\n")
        rc = cmd_run_analyze(project_root)
        if rc != 0:
            return rc
        ob = memory.ai_memory_dir(project_root) / "outbox"
        print(
            f"\n── Next (you) ──\n"
            f"1. Open {ob / 'analyst_prompt.md'} in Cursor → analyst role.\n"
            f"2. Save JSON only to:\n"
            f"   {ob / OUTBOX_ANALYST_RESULT}\n"
            f"3. {hint} ingest analyst --from-outbox\n"
            f"4. {hint} continue\n"
        )
        return 0

    if not tasks_list:
        print("→ Emitting manager prompt …\n")
        rc = cmd_run_plan(project_root)
        if rc != 0:
            return rc
        ob = memory.ai_memory_dir(project_root) / "outbox"
        print(
            f"\n── Next (you) ──\n"
            f"1. Open {ob / 'manager_prompt.md'} → manager role.\n"
            f"2. Save JSON only to:\n"
            f"   {ob / OUTBOX_MANAGER_RESULT}\n"
            f"3. {hint} ingest plan --from-outbox\n"
            f"4. {hint} continue\n"
        )
        return 0

    if not phases.first_pending_task(doc):
        print("No pending tasks. Run `status`.", file=sys.stderr)
        return 0

    print("→ Activating next task …\n")
    rc = cmd_run_next(project_root)
    if rc != 0:
        return rc
    doc2 = memory.load_tasks(project_root)
    active = None
    for t in doc2.get("tasks", []):
        if t.get("status") == "in_progress":
            active = t
            break
    if active:
        r = (active.get("role") or "task").lower()
        prompt_path = outbox_dir(project_root) / f"{r}_prompt.md"
        print(
            f"\n── Next (you) ──\n"
            f"Do the work using:\n"
            f"  {prompt_path}\n"
            f"Then:\n"
            f"  {hint} done {active['id']} --summary \"…\"\n"
            f"  {hint} continue\n"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    args = _parser().parse_args(argv)
    try:
        project_root = resolve_project_root(getattr(args, "project_root", None))
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 2

    if args.command == "init":
        return cmd_init(args, project_root)
    if args.command == "status":
        return cmd_status(project_root)
    if args.command in ("continue", "go"):
        return cmd_continue(project_root)
    if args.command == "run":
        if args.run_cmd == "analyze":
            return cmd_run_analyze(project_root)
        if args.run_cmd == "plan":
            return cmd_run_plan(project_root)
        if args.run_cmd == "next":
            return cmd_run_next(project_root)
    if args.command == "ingest":
        if args.ingest_cmd == "analyst":
            return cmd_ingest_analyst(args, project_root)
        if args.ingest_cmd == "plan":
            return cmd_ingest_plan(args, project_root)
    if args.command in ("complete-task", "done"):
        return cmd_complete_task(args, project_root)

    raise RuntimeError("unhandled command")


if __name__ == "__main__":
    raise SystemExit(main())

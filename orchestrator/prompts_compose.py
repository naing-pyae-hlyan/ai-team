"""Compose role prompts with context and task variables."""

from __future__ import annotations

from pathlib import Path

from orchestrator.paths import prompts_dir


def load_prompt(role_file: str) -> str:
    path = prompts_dir() / role_file
    if not path.is_file():
        raise FileNotFoundError(f"Prompt not found: {path}")
    return path.read_text(encoding="utf-8")


def compose_analyst_prompt(
    *,
    base_prompt: str,
    context_block: str,
    tree_summary: str,
) -> str:
    parts = [
        base_prompt.strip(),
        "",
        "---",
        "## Current context (from ai-memory/context.json)",
        context_block.strip(),
        "",
        "---",
        "## Repository tree (summary)",
        tree_summary.strip(),
        "",
        "Respond with the JSON object specified in your role instructions only.",
    ]
    return "\n".join(parts)


def compose_manager_prompt(
    *,
    base_prompt: str,
    context_block: str,
    analyst_block: str,
) -> str:
    parts = [
        base_prompt.strip(),
        "",
        "---",
        "## Project context",
        context_block.strip(),
        "",
        "---",
        "## Analyst output",
        analyst_block.strip(),
        "",
        "Respond with the JSON object specified in your role instructions only.",
    ]
    return "\n".join(parts)


def compose_task_prompt(
    *,
    base_prompt: str,
    task_block: str,
    context_snippet: str,
) -> str:
    parts = [
        base_prompt.strip(),
        "",
        "---",
        "## Task",
        task_block.strip(),
        "",
        "---",
        "## Context snippet",
        context_snippet.strip(),
    ]
    return "\n".join(parts)


def context_to_markdown(ctx: dict) -> str:
    lines = [
        f"- **project_name**: {ctx.get('project_name', '')}",
        f"- **goals**: {ctx.get('goals', '')}",
        f"- **stack_hints**: {ctx.get('stack_hints', [])}",
        f"- **constraints**: {ctx.get('constraints', '')}",
        f"- **last_phase**: {ctx.get('last_phase', '')}",
        f"- **auto_enqueue_tester**: {ctx.get('auto_enqueue_tester', True)}",
    ]
    return "\n".join(lines)


def analyst_output_to_markdown(analyst: dict | None) -> str:
    if not analyst:
        return "(none yet — run analyst first)"
    import json

    return json.dumps(analyst, indent=2, ensure_ascii=False)

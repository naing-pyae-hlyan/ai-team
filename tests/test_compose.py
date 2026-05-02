import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from orchestrator import prompts_compose


class TestCompose(unittest.TestCase):
    def test_compose_task_includes_description(self) -> None:
        base = "# Role\nDo work."
        body = prompts_compose.compose_task_prompt(
            base_prompt=base,
            task_block='{"description": "Fix bug in auth"}',
            context_snippet="- goals: test",
        )
        self.assertIn("Fix bug in auth", body)
        self.assertIn("Role", body)


if __name__ == "__main__":
    unittest.main()

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from orchestrator.main import cmd_continue
from orchestrator import memory


class TestContinue(unittest.TestCase):
    def test_continue_emits_analyst_when_no_context(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "ai-team").symlink_to(REPO, target_is_directory=True)
            memory.ensure_ai_memory(root)
            prev = os.getcwd()
            try:
                os.chdir(root)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = cmd_continue(root)
                self.assertEqual(rc, 0)
                p = memory.ai_memory_dir(root) / "outbox" / "analyst_prompt.md"
                self.assertTrue(p.is_file(), msg=f"expected {p}")
            finally:
                os.chdir(prev)


if __name__ == "__main__":
    unittest.main()

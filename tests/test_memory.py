import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from orchestrator import memory


class TestMemory(unittest.TestCase):
    def test_atomic_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory.ensure_ai_memory(root)
            ctx = memory.load_context(root)
            ctx["project_name"] = "t"
            memory.save_context(root, ctx)
            ctx2 = memory.load_context(root)
            self.assertEqual(ctx2["project_name"], "t")

    def test_append_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory.ensure_ai_memory(root)
            memory.append_log(root, phase="p", action="a", summary="s")
            log = memory.load_log(root)
            self.assertEqual(len(log["entries"]), 1)
            self.assertEqual(log["entries"][0]["summary"], "s")

    def test_corrupt_log_json_repaired(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = memory.ensure_ai_memory(root)
            (mem / "log.json").write_text("{}", encoding="utf-8")
            memory.ensure_ai_memory(root)
            memory.append_log(root, phase="init", action="x", summary="ok")
            log = memory.load_log(root)
            self.assertIn("entries", log)
            self.assertIsInstance(log["entries"], list)
            self.assertEqual(log["entries"][-1]["summary"], "ok")


if __name__ == "__main__":
    unittest.main()

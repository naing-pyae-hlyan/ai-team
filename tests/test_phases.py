import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from orchestrator import memory, phases


class TestPhases(unittest.TestCase):
    def test_validate_analyst_json(self) -> None:
        data = {
            "architecture": "x",
            "modules": [],
            "issues": [],
            "suggestions": [],
        }
        out = phases.validate_analyst_json(data)
        self.assertEqual(out["architecture"], "x")

    def test_validate_manager_tasks(self) -> None:
        data = {
            "tasks": [
                {
                    "id": "1",
                    "role": "builder",
                    "type": "impl",
                    "description": "Do thing",
                }
            ]
        }
        tasks = phases.validate_manager_tasks_json(data)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["role"], "builder")

    def test_reject_manager_as_task_role(self) -> None:
        data = {
            "tasks": [
                {
                    "id": "1",
                    "role": "manager",
                    "type": "plan",
                    "description": "bad",
                }
            ]
        }
        with self.assertRaises(ValueError):
            phases.validate_manager_tasks_json(data)

    def test_enqueue_tester_after_builder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory.ensure_ai_memory(root)
            ctx = memory.load_context(root)
            ctx["auto_enqueue_tester"] = True
            memory.save_context(root, ctx)
            memory.save_tasks(
                root,
                {
                    "tasks": [
                        {
                            "id": "b1",
                            "role": "builder",
                            "type": "x",
                            "description": "build",
                            "status": "done",
                            "artifacts": {},
                            "parent_task_id": None,
                        }
                    ]
                },
            )
            t = phases.find_task_by_id(memory.load_tasks(root), "b1")
            assert t is not None
            new_t = phases.maybe_enqueue_tester_after_builder(root, t)
            self.assertIsNotNone(new_t)
            self.assertEqual(new_t["role"], "tester")
            doc = memory.load_tasks(root)
            self.assertEqual(len(doc["tasks"]), 2)

    def test_no_duplicate_tester_enqueue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory.ensure_ai_memory(root)
            memory.save_tasks(
                root,
                {
                    "tasks": [
                        {
                            "id": "b1",
                            "role": "builder",
                            "type": "x",
                            "description": "build",
                            "status": "done",
                            "artifacts": {},
                            "parent_task_id": None,
                        },
                        {
                            "id": "t1",
                            "role": "tester",
                            "type": "x",
                            "description": "test",
                            "status": "pending",
                            "artifacts": {},
                            "parent_task_id": "b1",
                        },
                    ]
                },
            )
            t = phases.find_task_by_id(memory.load_tasks(root), "b1")
            assert t is not None
            new_t = phases.maybe_enqueue_tester_after_builder(root, t)
            self.assertIsNone(new_t)


if __name__ == "__main__":
    unittest.main()

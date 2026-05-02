import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from orchestrator.paths import find_host_project_root, resolve_project_root


class TestPaths(unittest.TestCase):
    def test_nearest_host_with_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            real_ai_team = REPO
            (tmp_path / "ai-team").symlink_to(real_ai_team, target_is_directory=True)
            sub = tmp_path / "a" / "b"
            sub.mkdir(parents=True)
            prev = os.getcwd()
            try:
                os.chdir(sub)
                root = find_host_project_root()
                self.assertEqual(root, tmp_path)
                r = resolve_project_root()
                self.assertEqual(r, tmp_path)
            finally:
                os.chdir(prev)

    def test_explicit_project_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            (tmp_path / "ai-team").mkdir()
            r = resolve_project_root(explicit=str(tmp_path))
            self.assertEqual(r, tmp_path)


if __name__ == "__main__":
    unittest.main()

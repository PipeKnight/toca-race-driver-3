"""A launcher can hand on an unusable standard input. The game and the steps of the setup have to start all the same."""
import ast
from pathlib import Path
import unittest

SCRIPTS = Path(__file__).parent


class StartInputTests(unittest.TestCase):
    def test_every_start_with_redirected_output_names_its_input(self):
        # Windows duplicates the inherited input as soon as one stream is redirected, and refuses that for a stale one.
        seen = 0
        for name in ("Run-PreparedWindows.py", "Warm-Card.py", "Warm-Programs.py", "PrepareWindows.py"):
            for node in ast.walk(ast.parse((SCRIPTS / name).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                        and node.func.value.id == "subprocess" and node.func.attr in ("run", "Popen", "call", "check_call", "check_output"):
                    names = {keyword.arg for keyword in node.keywords}
                    if node.func.attr == "check_output" or names & {"stdout", "stderr", "capture_output"}:
                        seen += 1
                        self.assertTrue(names & {"stdin", "input"}, f"{name}:{node.lineno}")
        self.assertTrue(seen)


if __name__ == "__main__":
    unittest.main()

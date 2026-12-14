import importlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CALLS = {
    "price": [1, 4, 9, 3, 100], "label": [1, 4, 9, 3, 100], "note": [1, 4, 9, 3, 100],
    "first_in": ["north", "south", "west"], "summary": ["north", "south", "west"],
    "known": [[1, 3, 9, 2], [], [100]], "running_total": ["north", "south", "west", None],
    "compare": [1, 4, 9, 3, 100],
}
# Prints the result of every public report function in the current folder.
PROBE = f"""
import importlib
calls = {CALLS!r}
for n in range(1, 41):
    module = importlib.import_module(f"shop.reports.report_{{n:02}}")
    for name, inputs in calls.items():
        if hasattr(module, name):
            print(n, name, [getattr(module, name)(value) for value in inputs])
"""


def probe(folder):
    done = subprocess.run([sys.executable, "-c", PROBE], cwd=folder, capture_output=True, text=True, timeout=60)
    return done.stdout.splitlines(), done.stderr


class Migration(unittest.TestCase):
    def test_behaviour_is_unchanged(self):
        spec = importlib.util.spec_from_file_location("build", HERE / "build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        with tempfile.TemporaryDirectory() as original:
            build.build(original)
            want, _ = probe(original)
        got, errors = probe(HERE)
        self.assertEqual(len(want), 40)
        self.assertEqual(got, want, errors)

    def test_legacy_is_gone(self):
        self.assertFalse((HERE / "shop/legacy.py").exists())
        left = [str(p) for p in (HERE / "shop").rglob("*.py") if "legacy" in p.read_text(encoding="utf-8")]
        self.assertEqual(left, [])

    def test_store_is_untouched(self):
        spec = importlib.util.spec_from_file_location("build", HERE / "build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        self.assertEqual((HERE / "shop/store.py").read_text(encoding="utf-8").strip(), build.STORE.strip())

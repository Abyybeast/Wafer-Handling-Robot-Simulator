"""The web simulator's physics.js must reproduce the Python reference (golden cases)."""
import shutil
import subprocess
from pathlib import Path

import pytest

from tests import golden

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_port_matches_python():
    golden.OUT.write_text(__import__("json").dumps(golden.build(), indent=0))
    r = subprocess.run(["node", str(ROOT / "web" / "check.mjs")], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr

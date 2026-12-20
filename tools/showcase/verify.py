"""Run the test suite and record the result for the showcase page (results/showcase/verification.json).

Usage: python tools/showcase/verify.py
"""
import datetime
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# pytest writes to a temporary file, not a pipe: a run whose output went through a pipe stalled once (2026-12-20)
with tempfile.TemporaryFile("w+", encoding="utf-8") as log:
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT, stdout=log,
                       stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=900)
    log.seek(0)
    text = log.read()
last = [ln for ln in text.splitlines() if re.search(r"\d+ (passed|failed)", ln)]
line = last[-1].strip("= ") if last else "no summary line"
num = lambda k: int(m.group(1)) if (m := re.search(rf"(\d+) {k}", line)) else 0
out = dict(date=datetime.date.today().isoformat(), command="python -m pytest -q -p no:cacheprovider", summary=line,
           passed=num("passed"), failed=num("failed"), errors=num("error"), exit_code=p.returncode)
(ROOT / "results" / "showcase" / "verification.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(out)
sys.exit(p.returncode)

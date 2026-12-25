"""Run the test suite and record the result for the showcase page (results/showcase/verification.json).

Every test file runs in a pytest of its own, four at a time, so that the suite takes minutes less than in one process.
The counts are added up. A file that fails or runs too long makes the whole record fail.

Usage: python tools/showcase/verify.py
"""
import datetime
import json
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKERS, LIMIT = 4, 900                     # test files at a time, seconds per file
CMD = ["-m", "pytest", "-q", "-p", "no:cacheprovider"]


def one(path):
    """One test file. pytest writes to a temporary file, not a pipe: a run whose output went through a pipe stalled once (2026-12-20)."""
    t = time.time()
    with tempfile.TemporaryFile("w+", encoding="utf-8") as log:
        try:
            code = subprocess.run([sys.executable, *CMD, str(path)], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=LIMIT).returncode
        except subprocess.TimeoutExpired:
            code = 124
        log.seek(0)
        text = log.read()
    n = {k: sum(int(x) for x in re.findall(rf"(\d+) {k}", text.strip().splitlines()[-1] if text.strip() else "")) for k in ("passed", "failed", "error", "skipped")}
    print(f"{path.name:32} {n['passed']:4} passed {n['failed']} failed {n['error']} errors  {time.time() - t:5.0f} s" + ("" if code == 0 else f"  EXIT {code}\n{text[-3000:]}"), flush=True)
    return code, n


files = sorted((ROOT / "tests").glob("test_*.py"), key=lambda p: -p.stat().st_size)      # the long ones first
t0 = time.time()
with ThreadPoolExecutor(WORKERS) as pool:
    done = list(pool.map(one, files))
total = {k: sum(n[k] for _, n in done) for k in ("passed", "failed", "error", "skipped")}
bad = [f.name for f, (code, _) in zip(files, done) if code]
rec = dict(date=datetime.date.today().isoformat(), command="python -m pytest", summary=f"{total['passed']} passed, {total['skipped']} skipped in {time.time() - t0:.0f} s, {len(files)} files, {WORKERS} at a time",
           passed=total["passed"], failed=total["failed"], errors=total["error"], exit_code=1 if bad else 0)
(ROOT / "results" / "showcase" / "verification.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
print(rec, bad)
sys.exit(1 if bad else 0)

"""Build the YAI Singapore submission folder and its zip from files already in the repository.

  python tools/make_submission.py                 writes ../submission/<package>/ and ../submission/<package>.zip
  python tools/make_submission.py --out D:/elsewhere

The folder sits next to the repository, not inside it, so nothing here is committed. Nothing is generated from new
numbers: the deck PDF and PPTX must already be exported (presentation-assets/deck/README.md), the demo pages are the
built docs/agent.html and docs/showcase.html, and the headline numbers are read from results/summary.csv.

The Markdown documents are also printed to PDF with Google Chrome when the `markdown` package is installed
(pip install markdown); without it they are copied as .md only. The README of the package lists every placeholder
still open in the deck and the documents, so rebuild after filling them in.

The script refuses to write into a Syncthing folder (one with a .stfolder above it) and only deletes a package
folder that it made itself.
"""
from __future__ import annotations

import argparse
import csv
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PACKAGE = "Wafer_Robot_AI_Agent_YAI_2026-27"
MARKER = ".made_by_make_submission"
REPO_URL = "https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator"
BRANCH = "main"
PR_URLS = (REPO_URL + "/pull/7", REPO_URL + "/pull/8")
PAGES_URL = "https://abyybeast.github.io/Wafer-Handling-Robot-Simulator"

# (source in the repository, folder in the package, what it is)
FILES = [
    ("presentation-assets/deck/export/Wafer_Robot_AI_Agent_Deck.pdf", "01_slides",
     "The 20-slide deck."),
    ("presentation-assets/deck/export/Wafer_Robot_AI_Agent_Deck.pptx", "01_slides",
     "The same 20 slides for PowerPoint, one picture per slide, with the speaker notes."),
    ("docs/index.html", "02_demo",
     "Start page: what the project is, the headline numbers, the loop, where the agent beats the fixed rule and "
     "where it does not. Links to the other pages in the same folder."),
    ("presentation-assets/video/export/Wafer_Robot_AI_Agent_story.mp4", "02_demo",
     "Video, under 2 minutes, recorded from these pages by tools/record_story.js: start page, the guided story of "
     "scenario S3, the results, the 3D showcase."),
    ("docs/agent.html", "02_demo",
     "Replay demo. Opens in any browser without login or API key and plays the recorded agent and baseline runs "
     "of all 24 scenarios. Press Guided story for a one-minute walk through scenario S3, with the sense, decide, "
     "check and act panel for every step."),
    ("docs/showcase.html", "02_demo",
     "3D showcase: the tool from the project's own CAD model in an illustrative fab bay, with the KPIs over 4 runs. "
     "Links to agent.html in the same folder."),
    ("docs/sim.html", "02_demo",
     "Physics simulator of the robot and the tool (motion, wafer slip, throughput). Built before the competition "
     "window; the agent runs on its models. Included so the links between the pages work offline."),
    ("presentation-assets/gif/stuck_wafer_recovery_S3_agent.gif", "02_demo",
     "Short clip of scenario S3: a wafer sticks to the PM3 chuck, the agent rechecks, retries and takes PM3 out "
     "of use."),
    ("results/summary.csv", "04_results", "Totals over 24 scenarios per controller (run 0)."),
    ("results/results.csv", "04_results", "One row per scenario and controller."),
    ("results/results.md", "04_results", "The same table as text."),
    ("results/repeats/spread.md", "04_results", "Spread over the 4 agent runs."),
    ("results/trials.md", "04_results", "Test plan and the 162 trials: success rate, false alarms and response time, "
     "agent versions 2 and 3 against the fixed-rule baseline, on the 24 test scenarios and the 6 check scenarios."),
    ("results/versions/compare.md", "04_results", "Agent version 2 against version 3: trials, low-confidence pauses, "
     "unsafe proposals and cost per run."),
    ("results/trials.csv", "04_results", "One row per trial."),
    ("results/wrong_decisions.md", "04_results", "Every case where the agent was wrong, kept on purpose."),
    ("presentation-assets/figures/fig_throughput_agent_vs_baseline.png", "04_results/figures", "Wafers/h per scenario."),
    ("presentation-assets/figures/fig_robot_idle_agent_vs_baseline.png", "04_results/figures", "Robot idle time per scenario."),
    ("presentation-assets/figures/fig_recovery_by_fault_type.png", "04_results/figures", "Faults handled per fault type."),
    ("presentation-assets/figures/fig_timeline_S3_agent.png", "04_results/figures", "Timeline of S3, agent."),
    ("presentation-assets/figures/fig_timeline_S3_baseline.png", "04_results/figures", "Timeline of S3, baseline."),
    ("presentation-assets/poster/export/Wafer_Robot_AI_Agent_YAI_2026-27_Poster_v02.pdf", "05_extra",
     "One-page poster (A-series, extra material, not a required item). Rebuild with "
     "presentation-assets/poster/README.md."),
]

# Markdown documents: printed to PDF in 03_documents (and copied as .md when no converter is available)
DOCS = [
    ("docs/project-intro.md", "Project intro: problem, what the AI does, how it was tested."),
    ("docs/design-note.md", "One-page design note: the sense, decide, check, act loop, why a fixed rule is not "
     "enough."),
    ("docs/safety-and-versions.md", "The fail-safe, the safety rules with the test for each, and the versions."),
    ("docs/v3-test-plan.md", "Test plan for agent version 3, written before its runs, with the result added after."),
    ("docs/ai-tools-used.md", "Every AI tool and model used, what it did, and what I decided myself."),
    ("docs/process-log-notes.md", "Dated process notes: what was decided, what failed, what changed."),
    ("docs/known-limits.md", "Known limits and assumptions."),
]

# Text that marks something the author still has to fill in
# (bracketed gaps in any case; the capitalised markers only in capitals, so "to write the code" is not one)
PLACEHOLDER = re.compile(
    r"(?i:\[(?:Your name|name|University[^\]]*|Photo|One line[^\]]*|One sentence[^\]]*|study programme)\])"
    r"|TO FILL IN|TO WRITE|TO ADD|\(to confirm by me\)")
REFLECTION = re.compile(r"\(to write at the end\)")
# The process log is a dated record: older entries quote placeholders that were filled later, so only the
# unwritten reflection counts there.
SCAN = [("presentation-assets/deck/deck.html", PLACEHOLDER), ("docs/ai-tools-used.md", PLACEHOLDER),
        ("docs/project-intro.md", PLACEHOLDER), ("docs/known-limits.md", PLACEHOLDER),
        ("docs/design-note.md", PLACEHOLDER), ("docs/safety-and-versions.md", PLACEHOLDER),
        ("docs/v3-test-plan.md", PLACEHOLDER), ("presentation-assets/poster/poster_v2.html", PLACEHOLDER),
        ("docs/process-log-notes.md", REFLECTION)]

CSS = """
body { font-family: Arial, Helvetica, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1d1d1f;
       max-width: 180mm; margin: 0 auto; }
h1 { font-size: 18pt; margin: 0 0 8pt; } h2 { font-size: 13pt; margin: 16pt 0 6pt; border-bottom: 1px solid #ddd; }
h3 { font-size: 11pt; margin: 12pt 0 4pt; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 9pt; }
th, td { border: 1px solid #ccc; padding: 3pt 5pt; text-align: left; vertical-align: top; }
th { background: #f1ede8; } code { font-family: Consolas, monospace; font-size: 9pt; }
pre { background: #f6f4f1; padding: 6pt; white-space: pre-wrap; font-size: 8.5pt; }
.src { color: #777; font-size: 8pt; margin-top: 18pt; border-top: 1px solid #ddd; padding-top: 4pt; }
"""


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def in_syncthing(path: Path) -> Path | None:
    for p in [path, *path.parents]:
        if (p / ".stfolder").exists():
            return p
    return None


def find_chrome() -> str | None:
    cands = [os.environ.get("CHROME", ""),
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             shutil.which("google-chrome") or "", shutil.which("chromium") or ""]
    return next((c for c in cands if c and Path(c).exists()), None)


def md_to_pdf(src: Path, dst: Path, chrome: str, stamp: str) -> None:
    import markdown  # optional, see module docstring
    body = markdown.markdown(src.read_text(encoding="utf-8"), extensions=["tables", "fenced_code"])
    rel = src.relative_to(REPO).as_posix()
    page = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(src.stem)}</title>"
            f"<style>{CSS}</style></head><body>{body}<p class='src'>Source: {rel}, {stamp}</p></body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_html = Path(tmp) / (src.stem + ".html")
        tmp_html.write_text(page, encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--print-to-pdf-no-header", f"--print-to-pdf={dst}", tmp_html.as_uri()],
                       check=True, capture_output=True, timeout=120)
    if not dst.exists() or dst.stat().st_size == 0:
        raise RuntimeError(f"Chrome wrote no PDF for {rel}")


def placeholders() -> list[str]:
    out = []
    for rel, pattern in SCAN:
        for n, line in enumerate((REPO / rel).read_text(encoding="utf-8").splitlines(), 1):
            for m in pattern.finditer(line):
                text = re.sub(r"<[^>]+>", " ", line)
                text = re.sub(r"\s+", " ", text).strip()
                i = max(0, text.find(m.group(0)) - 40)
                out.append(f"- `{rel}:{n}`: `{m.group(0)}` in \"{text[i:i + 110].strip()}\"")
    return out


def size(p: Path) -> str:
    b = p.stat().st_size
    return f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{b / 1e3:.0f} kB" if b >= 1e3 else f"{b} B"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO.parent / "submission")
    a = ap.parse_args(argv)
    out_root = a.out.resolve()
    if out_root == REPO or REPO in out_root.parents:
        sys.exit("refusing to write the package inside the repository")
    st = in_syncthing(out_root)
    if st:
        sys.exit(f"refusing to write into the Syncthing folder {st}")

    missing = [s for s, _, _ in FILES if not (REPO / s).exists()] + [s for s, _ in DOCS if not (REPO / s).exists()]
    if missing:
        sys.exit("missing, build or export these first:\n  " + "\n  ".join(missing))

    pkg = out_root / PACKAGE
    if pkg.exists():
        if not (pkg / MARKER).exists():
            sys.exit(f"{pkg} exists and was not made by this script; move it away first")
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True)
    (pkg / MARKER).write_text("made by tools/make_submission.py\n", encoding="utf-8")

    sha = git("rev-parse", "--short", "HEAD")
    dirty = bool(git("status", "--porcelain", "--untracked-files=no"))
    stamp = f"commit {sha}{' plus uncommitted changes' if dirty else ''} on {date.today().isoformat()}"

    rows = []
    for src, folder, what in FILES:
        dst = pkg / folder / Path(src).name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / src, dst)
        rows.append((dst, what))

    chrome = find_chrome()
    try:
        import markdown  # noqa: F401
        can_pdf = chrome is not None
    except ImportError:
        can_pdf = False
    for src, what in DOCS:
        s = REPO / src
        if can_pdf:
            dst = pkg / "03_documents" / (s.stem + ".pdf")
            dst.parent.mkdir(parents=True, exist_ok=True)
            md_to_pdf(s, dst, chrome, stamp)
        else:
            dst = pkg / "03_documents" / s.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, dst)
        rows.append((dst, what))

    with open(REPO / "results/summary.csv", newline="", encoding="utf-8") as f:
        sm = {r["policy"]: r for r in csv.DictReader(f)}
    ag, bl = sm["agent"], sm["baseline"]
    with open(REPO / "results/trials.csv", newline="", encoding="utf-8") as f:
        tr = [r for r in csv.DictReader(f) if r["set"] == "test"]
    ok = {c: sum(1 for r in tr if r["controller"] == c and r["success"] == "True")
          for c in ("baseline", "agent v2 run 0")}
    agent_all = [r for r in tr if r["controller"].startswith("agent v2")]
    ok_all = sum(1 for r in agent_all if r["success"] == "True")
    timed = [r for r in tr if r["controller"] == "agent v2 run 0" and r["mean_answer_s"]]
    calls0 = sum(int(r["model_calls"]) for r in timed)
    answer0 = sum(int(r["model_calls"]) * float(r["mean_answer_s"]) for r in timed) / calls0
    v3 = [r for r in tr if r["controller"] == "agent v3 run 0"]
    ok3, fa3 = sum(1 for r in v3 if r["success"] == "True"), sum(int(r["false_alarms"]) for r in v3)
    todo = placeholders()

    rows.sort(key=lambda r: r[0].relative_to(pkg).as_posix())
    table = "\n".join(f"| `{p.relative_to(pkg).as_posix()}` | {size(p)} | {w} |" for p, w in rows)
    disclosure = "03_documents/ai-tools-used." + ("pdf" if can_pdf else "md")
    readme = f"""# Wafer robot AI agent: YAI Singapore Youth AI Hackathon 2026/27

University division · AI Robotics & Smart Devices track · solo entry · Afif Cahya Kautsar

A language model (Claude Opus 5.5 through the Anthropic API) schedules every move of the transfer robot in a
simulated 300 mm cluster tool and gives a one-line reason and a confidence for each move. Seven rules in plain
Python code (G1 to G7) check every move before the robot moves, and the tool pauses for the operator when the state
is unsafe or the model is unsure (confidence below 0.6). A fixed-rule scheduler runs the same 24 seeded scenarios
for comparison.

Over the 24 scenarios (simulation, `04_results/summary.csv`, run 0):

| | Fixed-rule baseline | Agent |
|---|---|---|
| Mean wafers/h | {bl["mean_wph"]} | {ag["mean_wph"]} |
| Operator pauses (false alarms) | {bl["operator_pauses"]} ({bl["avoidable_pauses"]}) | {ag["operator_pauses"]} ({ag["avoidable_pauses"]}) |
| Faults that stopped the tool | {bl["needed_operator"]} of {bl["faults"]} | {ag["needed_operator"]} of {ag["faults"]} |
| Wrong decisions (refused or interlocked) | {bl["wrong_decisions"]} | {ag["wrong_decisions"]} |
| Wafers done | {bl["wafers_done"]} of {bl["wafers_total"]} | {ag["wafers_done"]} of {ag["wafers_total"]} |
| Successful trials (no false alarm, nothing wrong) | {ok["baseline"]} of 24 | {ok["agent v2 run 0"]} of 24 ({ok_all} of {len(agent_all)} over 4 runs) |
| Response time per decision | under 1 ms (plain code) | {answer0:.2f} s mean model answer ({calls0} calls) |

The agent above is version 2, which the demo replays. Version 3 gives the reason before the action
(`03_documents/v3-test-plan.{"pdf" if can_pdf else "md"}`): {ok3} of {len(v3)} successful trials with {fa3} false alarms in one
run. It tied version 2 on 6 new check scenarios, so the demo stays on version 2 (`04_results/compare.md`).

The test plan and every trial are in `04_results/trials.md`, the spread over 4 agent runs in
`04_results/spread.md`, and the cases where the agent was wrong in `04_results/wrong_decisions.md`. All results
come from the simulator; no hardware was used.

## Open first

1. `01_slides/Wafer_Robot_AI_Agent_Deck.pdf`: the deck, 20 slides.
2. `02_demo/Wafer_Robot_AI_Agent_story.mp4`: the video, under 2 minutes.
3. `02_demo/index.html`: double-click it. It opens in any browser, offline, without login or API key. Press
   "Watch the guided story", or open the replay (`agent.html`) and pick any scenario and controller.
4. `02_demo/showcase.html`: the tool in 3D, with the numbers and their sources.
5. `03_documents/design-note.{"pdf" if can_pdf else "md"}`: the loop on one page and why a fixed rule is not enough.
6. `{disclosure}`: which AI tools did what, and what I decided myself.

The pages are also online, without login: {PAGES_URL}/ (start page; GitHub Pages, served from the `main`
branch). The guided story opens directly at {PAGES_URL}/agent.html#story.

## Where each required item is

University, AI Robotics & Smart Devices ("Minimum to qualify" on yai.sg, read 2026-12-21):

| Required item | Where |
|---|---|
| Demo judges can open | `02_demo/index.html` and `02_demo/agent.html` (offline), {PAGES_URL}/ (online), video `02_demo/Wafer_Robot_AI_Agent_story.mp4` |
| Boss Check: the loop works, and why AI beats a simple rule | Guided story and the sense, decide, check, act panel in `02_demo/agent.html`; "Why not a fixed rule?" on `02_demo/index.html` |
| Short project intro | `03_documents/project-intro.{"pdf" if can_pdf else "md"}` |
| One-page design note: inputs, model, decision, outputs; why a fixed rule is not enough | `03_documents/design-note.{"pdf" if can_pdf else "md"}` |
| Test plan written before testing | `04_results/trials.md` (section "Test plan"), `03_documents/v3-test-plan.{"pdf" if can_pdf else "md"}` |
| 20+ trials: success rate, response time, false alarms against a simple non-AI version | `04_results/trials.md`, `04_results/trials.csv` |
| Fail-safe, safety notes, at least 3 versions | `03_documents/safety-and-versions.{"pdf" if can_pdf else "md"}` |
| Known limits | `03_documents/known-limits.{"pdf" if can_pdf else "md"}` |
| Dated process log with individual reflection | `03_documents/process-log-notes.{"pdf" if can_pdf else "md"}` |
| Disclosure of AI tools | `{disclosure}` |
| Proof of eligibility | Sent separately through the submission form |

## Files

| File | Size | What it is |
|---|---|---|
{table}

## Code and running it yourself

Repository: {REPO_URL} (public), branch `{BRANCH}`; the agent work came in through pull requests
{" and ".join(PR_URLS)}. This package was built from {stamp}.

```
git clone {REPO_URL}
cd Wafer-Handling-Robot-Simulator
git checkout {BRANCH}
pip install -r requirements.txt
python -m pytest                              # the repository's tests
python -m wafer_agent.harness --replay        # all 24 scenarios from the recorded model answers, no API call
python -m wafer_agent.live S3                 # live mode: your own Anthropic credentials, on your machine
```

The API key is never in a page or in the repository. Live mode reads it from `ant auth login` or the
`ANTHROPIC_API_KEY` environment variable.

## Still to fill in before sending

{chr(10).join(todo) if todo else "Nothing found."}

Rebuild this folder after filling them in: `python tools/make_submission.py` from the repository.
"""
    (pkg / "00_README.md").write_text(readme, encoding="utf-8")

    zpath = out_root / (PACKAGE + ".zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(pkg.rglob("*")):
            if p.is_file() and p.name != MARKER:
                z.write(p, p.relative_to(out_root).as_posix())

    print(f"package: {pkg}")
    for p in sorted(pkg.rglob("*")):
        if p.is_file() and p.name != MARKER:
            print(f"  {p.relative_to(pkg).as_posix():60s} {size(p)}")
    print(f"zip: {zpath} ({size(zpath)})")
    print(f"documents: {'PDF via Chrome' if can_pdf else 'Markdown only (pip install markdown for PDF)'}")
    print(f"open placeholders: {len(todo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

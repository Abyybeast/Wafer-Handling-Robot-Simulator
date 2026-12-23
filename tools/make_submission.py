"""Build the YAI Singapore submission folder and its zip from files already in the repository.

  python tools/make_submission.py                 writes ../submission/<package>/ and ../submission/<package>.zip
  python tools/make_submission.py --out D:/elsewhere

The package holds one copy of each thing a judge opens (start page, deck, poster, video, intro, design note, process
log) and one folder, Supporting_Files, with the other documents the brief asks for. The demo itself is online; the
code and the raw results are in the public repository, so neither is copied in.

The folder sits next to the repository, not inside it, so nothing here is committed. The deck PDF, the poster PNG and
the video must already be exported. The documents are printed to PDF with Google Chrome (pip install markdown). The
gaps the author still has to fill in are listed on the console, not in the package.

The script refuses to write into a Syncthing folder (one with a .stfolder above it) and only deletes a package
folder that it made itself.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PACKAGE = "Wafer_Robot_AI_Agent_YAI_2026-27"
MARKER = ".made_by_make_submission"
REPO_URL = "https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator"
BRANCH = "main"
PAGES_URL = "https://abyybeast.github.io/Wafer-Handling-Robot-Simulator"

SUPPORT = "Supporting_Files/"
# (source in the repository, name in the package, what it is)
FILES = [
    ("presentation-assets/deck/export/Wafer_Robot_AI_Agent_Deck.pdf", "1_Pitch_Deck.pdf", "20 slides"),
    ("presentation-assets/poster/export/Wafer_Robot_AI_Agent_YAI_2026-27_Poster_v07.png", "2_Poster.png",
     "The project on one page"),
    ("presentation-assets/video/export/Wafer_Robot_AI_Agent_story.mp4", "3_Demo_Video.mp4",
     "Under 2 minutes, with sound: two recorded runs, one note about a chamber and one unsafe note"),
]
# Markdown documents, printed to PDF
DOCS = [
    ("docs/project-intro.md", "4_Project_Intro.pdf", "Problem, what the AI does, test method, results"),
    ("docs/design-note.md", "5_Design_Note.pdf", "One page: inputs, decision, outputs, and why a rule alone is not enough"),
    ("docs/process-log-notes.md", "6_Process_Log.pdf", "Dated process log and reflection"),
    ("docs/v4-test-plan.md", SUPPORT + "Test_Plan.pdf", "Test plan of the final agent, written before its first run, and every change after it"),
    ("results/v4/compare.md", SUPPORT + "Results.pdf",
     "Every run of versions 4 and 5 against three rules without AI: success, broken orders, false alarms, answer time"),
    ("results/stress/stress.md", SUPPORT + "Stress_Test.pdf", "A bad controller in place of the AI, 3,000 runs; and new kinds of fault, before and after one added rule"),
    ("results/trials.md", SUPPORT + "Earlier_Trials_v2_v3.pdf", "Test plan and 162 trials of agent versions 2 and 3, which lost to a better rule later"),
    ("docs/safety-and-versions.md", SUPPORT + "Safety_and_Versions.pdf", "Fail-safe, safety rules with their tests, the versions (at least 3 required)"),
    ("docs/known-limits.md", SUPPORT + "Known_Limits.pdf", "Limits and assumptions"),
    ("docs/ai-tools-used.md", SUPPORT + "AI_Tools_Used.pdf", "Which AI did what, and what I decided"),
]

# Text that marks something the author still has to fill in
# (bracketed gaps in any case; the capitalised markers only in capitals, so "to write the code" is not one)
PLACEHOLDER = re.compile(
    r"(?i:\[(?:Your name|name|University[^\]]*|Photo|One line[^\]]*|One sentence[^\]]*|study programme)\])"
    r"|TO FILL IN|TO WRITE|TO ADD|TO DO by me|\(to confirm by me\)|Not yet checked by me")
REFLECTION = re.compile(r"\(to write at the end\)")
# The process log is a dated record: older entries quote placeholders that were filled later, so only the
# unwritten reflection counts there.
SCAN = [("presentation-assets/deck/deck.html", PLACEHOLDER), ("docs/ai-tools-used.md", PLACEHOLDER),
        ("docs/project-intro.md", PLACEHOLDER), ("docs/known-limits.md", PLACEHOLDER),
        ("docs/design-note.md", PLACEHOLDER), ("docs/safety-and-versions.md", PLACEHOLDER),
        ("docs/v4-test-plan.md", PLACEHOLDER), ("presentation-assets/poster/poster_v2.html", PLACEHOLDER),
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


def md_to_pdf(text: str, rel: str, dst: Path, chrome: str, stamp: str) -> None:
    import markdown
    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    page = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(dst.stem.lstrip('0123456789_').replace('_', ' '))}</title>"
            f"<style>{CSS}</style></head><body>{body}<p class='src'>{rel}{stamp}</p></body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_html = Path(tmp) / (dst.stem + ".html")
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

    missing = [s for s, _, _ in FILES + DOCS if not (REPO / s).exists()]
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

    chrome = find_chrome()
    if not chrome:
        sys.exit("Google Chrome not found; it prints the documents to PDF")
    (pkg / SUPPORT).mkdir()
    for src, name, _ in FILES:
        shutil.copy2(REPO / src, pkg / name)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda d: md_to_pdf((REPO / d[0]).read_text(encoding="utf-8"), f"Source: {d[0]}, ", pkg / d[1],
                                        chrome, stamp), DOCS))

    with open(REPO / "results/v4/compare.csv", newline="", encoding="utf-8") as f:
        cmp_rows = list(csv.DictReader(f))

    def both(controller: str) -> dict:
        """Both note sets together, first run of each."""
        rows = [next(r for r in cmp_rows if r["set"] == s and r["controller"] == controller) for s in ("notes", "notes2")]
        n = [int(r["trials"]) for r in rows]
        out = {k: sum(int(r[k]) for r in rows) for k in ("trials", "successful", "broken_orders", "false_alarms", "wrong_decisions")}
        return out | {"wph": sum(float(r["wafers_per_hour"]) * k for r, k in zip(rows, n)) / sum(n)}

    v5, kw, sr = both("v5"), both("keyword_rule"), both("smart_rule")
    messy = {r["controller"]: r["successful"] for r in cmp_rows if r["set"] == "messy"}
    fault = {c: next(r for r in cmp_rows if r["set"] == "test" and r["controller"] == c) for c in ("smart_rule", "v5")}
    # Live answers only: version 5 replayed version 4's answers on the first set, and a replayed answer takes no time.
    answers = [d["agent"] for s in ("notes_v4_r1", "notes_v4_r2", "notes_v4_r3", "notes2_v5_r1")
               for d in json.loads((REPO / "results/v4" / s / "detail.json").read_text(encoding="utf-8")).values()]
    answer_s = sum(a["api_calls"] * (a["mean_latency_s"] or 0) for a in answers) / sum(a["api_calls"] for a in answers)
    todo = placeholders()

    def listing(prefix: str) -> str:
        return "\n".join(f"| {n.removeprefix(SUPPORT)} | {w} |" for _, n, w in FILES + DOCS if n.startswith(SUPPORT) == bool(prefix))

    start = f"""<style>h2 {{ margin: 6pt 0 2pt; }} th, td {{ padding: 1.2pt 5pt; }} p {{ margin: 4pt 0; }} .src {{ margin-top: 5pt; padding-top: 3pt; }}</style>

# Wafer Robot + AI Agent

YAI Singapore Youth AI Hackathon 2026/27 · University division · AI Robotics & Smart Devices · solo entry ·
Afif Cahya Kautsar

People on shift type what they need in their own words. An AI agent turns those notes into moves of the wafer robot in a
simulated 300 mm cluster tool. A rule in plain code does the routine and the machine faults; while a note is in force, the
language model decides. Seven rules in code check every move, and the tool asks a person when the state is unsafe or
the model is unsure. Everything is simulation; there is no hardware.

**Open the demo, no login:** [{PAGES_URL}/]({PAGES_URL}/)
**Boss Check:** [guided story, one minute]({PAGES_URL}/agent.html#story) · [You decide: pick the robot's moves]({PAGES_URL}/agent.html#play)
**Code and raw results:** [{REPO_URL}]({REPO_URL})

| 40 scenarios with notes, simulation | Rule, cannot read notes | Rule + keyword reader | AI agent |
|---|---|---|---|
| Done right (success) | {sr["successful"]} of {sr["trials"]} | {kw["successful"]} of {kw["trials"]} | **{v5["successful"]} of {v5["trials"]}** |
| Orders in notes broken | {sr["broken_orders"]} | {kw["broken_orders"]} | **{v5["broken_orders"]}** |
| Needless operator calls | {sr["false_alarms"]} | {kw["false_alarms"]} | {v5["false_alarms"]} |
| Wrong decisions | {sr["wrong_decisions"]} | {kw["wrong_decisions"]} | {v5["wrong_decisions"]} |
| Mean wafers per hour | {sr["wph"]:.1f} | {kw["wph"]:.1f} | {v5["wph"]:.1f} |
| Mean response time per decision | under 1 ms | under 1 ms | {answer_s:.1f} s |

The second set again with typing errors and real maintenance records in between: agent {messy["v5"]} of 24, keyword reader {messy["keyword_rule"]}. On machine faults without notes the agent is the rule: {fault["v5"]["successful"]} of {fault["v5"]["trials"]} for both. Older versions that let the model
handle faults did worse. With a bad controller in place of the AI, 3,000 runs had 318 collisions without the safety code, 0 with it.

## Main files

| File | What it is |
|---|---|
{listing("")}

## Supporting_Files

| File | What it is |
|---|---|
{listing(SUPPORT)}

Proof of eligibility is sent through the submission form.
""".replace("/)\n**", "/)<br>\n**").replace("#story)\n**", "#story)<br>\n**").replace("#play)\n**", "#play)<br>\n**")
    md_to_pdf(start, "", pkg / "0_Start_Here.pdf", chrome, f"Built from {stamp}. File paths inside the documents refer to the repository.")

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
    print(f"still to fill in by the author: {len(todo)}")
    print("\n".join(todo))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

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
    ("presentation-assets/poster/export/Wafer_Robot_AI_Agent_YAI_2026-27_Poster_v03.png", "2_Poster.png",
     "The project on one page"),
    ("presentation-assets/video/export/Wafer_Robot_AI_Agent_story.mp4", "3_Demo_Video.mp4",
     "Under 2 minutes: one recorded fault from start to finish"),
]
# Markdown documents, printed to PDF
DOCS = [
    ("docs/project-intro.md", "4_Project_Intro.pdf", "Problem, what the AI does, test method, results"),
    ("docs/design-note.md", "5_Design_Note.pdf", "One page: the loop, and why a fixed rule is not enough"),
    ("docs/process-log-notes.md", "6_Process_Log.pdf", "Dated process log and reflection"),
    ("results/trials.md", SUPPORT + "Test_Plan_and_Trials.pdf",
     "Test plan written before testing; 162 trials: success rate, false alarms, response time against the fixed rule"),
    ("docs/v3-test-plan.md", SUPPORT + "Agent_Version_3_Test_Plan.pdf", "Plan and result for the newest agent version"),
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
    todo = placeholders()

    def listing(prefix: str) -> str:
        return "\n".join(f"| {n.removeprefix(SUPPORT)} | {w} |" for _, n, w in FILES + DOCS if n.startswith(SUPPORT) == bool(prefix))

    start = f"""<style>h2 {{ margin: 9pt 0 4pt; }} th, td {{ padding: 2pt 5pt; }} p {{ margin: 6pt 0; }} .src {{ margin-top: 8pt; }}</style>

# Wafer Robot + AI Agent

YAI Singapore Youth AI Hackathon 2026/27 · University division · AI Robotics & Smart Devices · solo entry ·
Afif Cahya Kautsar

A language model schedules every move of the wafer robot in a simulated 300 mm cluster tool and explains each move in
one line. Seven rules in plain code check the move first, and the tool asks a person when the state is unsafe or the
model is unsure. Everything is simulation; there is no hardware.

**Open the demo, no login:** [{PAGES_URL}/]({PAGES_URL}/)
**Boss Check, guided story of about one minute:** [{PAGES_URL}/agent.html#story]({PAGES_URL}/agent.html#story)
**Code and raw results:** [{REPO_URL}]({REPO_URL})

| 24 scenarios, simulation | Fixed rule | Agent (run 0) |
|---|---|---|
| Mean wafers per hour | {bl["mean_wph"]} | {ag["mean_wph"]} |
| Faults that stopped the tool | {bl["needed_operator"]} of {bl["faults"]} | {ag["needed_operator"]} of {ag["faults"]} |
| Successful trials | {ok["baseline"]} of 24 | {ok["agent v2 run 0"]} of 24 ({ok_all} of {len(agent_all)} over 4 runs) |
| False alarms | {bl["avoidable_pauses"]} | {ag["avoidable_pauses"]} |
| Wafers done | {bl["wafers_done"]} of {bl["wafers_total"]} | {ag["wafers_done"]} of {ag["wafers_total"]} |
| Response time per decision | under 1 ms | {answer0:.2f} s |

## Main files

| File | What it is |
|---|---|
{listing("")}

## Supporting_Files

| File | What it is |
|---|---|
{listing(SUPPORT)}

Proof of eligibility is sent through the submission form.
""".replace("/)\n**", "/)<br>\n**").replace("#story)\n**", "#story)<br>\n**")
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

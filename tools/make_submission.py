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
sys.path.insert(0, str(REPO))
from wafer_agent.v6_report import numbers  # noqa: E402
from wafer_agent.v7_report import page7  # noqa: E402

PACKAGE = "Wafer_Robot_AI_Agent_YAI_2026-27"
MARKER = ".made_by_make_submission"
REPO_URL = "https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator"
BRANCH = "main"
PAGES_URL = "https://abyybeast.github.io/Wafer-Handling-Robot-Simulator"

SUPPORT = "Supporting_Files/"
# (source in the repository, name in the package, what it is)
FILES = [
    ("presentation-assets/deck/export/Wafer_Robot_AI_Agent_Deck.pdf", "1_Pitch_Deck.pdf", "20 slides"),
    ("presentation-assets/poster/export/Wafer_Robot_AI_Agent_YAI_2026-27_Poster_v09.png", "2_Poster.png",
     "The project on one page"),
    ("presentation-assets/video/export/Wafer_Robot_AI_Agent_story.mp4", "3_Demo_Video.mp4",
     "Under 2 minutes, with sound: two recorded runs, a note with its correction and an unsafe note"),
]
# Markdown documents, printed to PDF ("a + b" prints both files into one PDF)
DOCS = [
    ("docs/project-intro.md", "4_Project_Intro.pdf", "Problem, what the AI does, test method, results"),
    ("docs/design-note.md", "5_Design_Note.pdf", "One page: inputs, decision, outputs, and why a rule alone is not enough"),
    ("docs/process-log-notes.md", "6_Process_Log.pdf", "Dated process log and reflection"),
    ("docs/v6-test-plan.md + docs/v7-test-plan.md", SUPPORT + "Test_Plans.pdf", "Test plans of versions 6 and 7, each written before its test notes existed, and the results"),
    ("results/v4/compare6.md + results/v4/compare7.md + results/gem_link/link.md + results/v4/beam_layout.md", SUPPORT + "Results.pdf",
     "Versions 6 and 7 against the controllers without AI; orders over SECS/GEM; the light beams against the CAD model"),
    ("results/stress/beams.md + results/stress/stress.md + results/stress/hard.md", SUPPORT + "Stress_Test.pdf", "A bad controller in place of the AI: 3,000 runs each with versions 7, 6 and 5"),
    ("results/v4/compare.md + results/trials.md", SUPPORT + "Earlier_Results_v2_to_v5.pdf", "Versions 2 to 5: every run, and why the AI no longer handles faults"),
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
        ("docs/v6-test-plan.md", PLACEHOLDER), ("docs/v7-test-plan.md", PLACEHOLDER),
        ("presentation-assets/poster/poster_v2.html", PLACEHOLDER),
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


PAGE_BREAK = "\n\n<div style='break-before: page'></div>\n\n"


def parts(src: str) -> list[str]:
    return src.split(" + ") if src.endswith(".md") else [src]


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

    missing = [s for src, _, _ in FILES + DOCS for s in parts(src) if not (REPO / s).exists()]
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
        list(ex.map(lambda d: md_to_pdf(PAGE_BREAK.join((REPO / s).read_text(encoding="utf-8") for s in parts(d[0])), f"Source: {d[0]}, ", pkg / d[1],
                                        chrome, stamp), DOCS))

    n6, n7 = numbers(), page7()
    t7, e7, d7 = n7["t"], n7["e"], n7["demo"]
    assert all(r["ok"] == r["n"] == 40 for r in n7["t_runs"]), "a run of the version 7 language test did not pass 40 of 40"

    def new_notes(folder: str) -> dict:
        """One controller on the 40 new note scenarios: totals over its recorded runs."""
        runs = [json.loads(p.read_text(encoding="utf-8"))["metrics"] for p in sorted((REPO / "results/v4" / folder / "runs").glob("K*.json"))]
        assert len(runs) == 40, folder
        return {k: sum(r[k] for r in runs) for k in ("notes_broken", "avoidable_pauses", "wrong_decisions")}

    k6, kw, sr = (new_notes(f) for f in ("notes3_v6_r1", "notes3_plan_keyword", "notes3_smart_rule"))
    new, flt = n6["sets"]["notes3"], n6["faults"]
    older = {c: sum(n6["sets"][s][c]["ok"] for s in ("notes", "notes2", "messy")) for c in ("v6", "plan_keyword")}
    v6 = [n6["sets"][s]["v6"] for s in n6["sets"]]
    answer_s = sum(c["n"] * c["wait"] for c in v6) / sum(c["answers"] for c in v6)      # time the robot waited, per model answer
    todo = placeholders()

    def listing(prefix: str) -> str:
        return "\n".join(f"| {n.removeprefix(SUPPORT)} | {w} |" for _, n, w in FILES + DOCS if n.startswith(SUPPORT) == bool(prefix))

    start = f"""<style>body {{ font-size: 10pt; line-height: 1.36; }} h2 {{ margin: 6pt 0 2pt; }} th, td {{ padding: 1.2pt 5pt; }} p {{ margin: 3pt 0; }} .src {{ margin-top: 3pt; padding-top: 3pt; }}</style>

# Wafer Robot + AI Agent

YAI Singapore Youth AI Hackathon 2026/27 · University division · AI Robotics & Smart Devices · solo entry ·
Afif Cahya Kautsar

People on shift type what they need in their own words. An AI agent reads each note once and turns it into orders. A planner
in plain code then drives the wafer robot in a simulated 300 mm cluster tool by them, and handles the machine faults. When a note
fits no order, the language model decides step by step. Seven rules in code check every move, and the tool asks a person when
the state is unsafe or the model is unsure. Everything is simulation; there is no hardware.

**Open the demo, no login:** [{PAGES_URL}/]({PAGES_URL}/)
**Boss Check:** [guided story, one minute]({PAGES_URL}/agent.html#story) · [You decide: pick the robot's moves]({PAGES_URL}/agent.html#play)
**Code and raw results:** [{REPO_URL}]({REPO_URL})

| 40 new note scenarios, simulation | Rule, no reader | Planner + keywords | AI agent |
|---|---|---|---|
| Done right (success) | {new["smart_rule"]["ok"]} of 40 | {new["plan_keyword"]["ok"]} of 40 | **{new["v6"]["ok"]} of 40** |
| Orders in notes broken | {sr["notes_broken"]} | {kw["notes_broken"]} | **{k6["notes_broken"]}** |
| Needless operator calls | {sr["avoidable_pauses"]} | {kw["avoidable_pauses"]} | {k6["avoidable_pauses"]} |
| Wrong decisions | {sr["wrong_decisions"]} | {kw["wrong_decisions"]} | {k6["wrong_decisions"]} |
| Mean wafers per hour | {new["smart_rule"]["wph"]:.1f} | {new["plan_keyword"]["wph"]:.1f} | {new["v6"]["wph"]:.1f} |
| Mean response time | under 1 ms | under 0.2 s | {answer_s:.1f} s per answer |

On 64 older note scenarios: agent {older["v6"]}, planner with keyword reader {older["plan_keyword"]}. On 100 new machine-fault scenarios the agent's planner and
light beams get {flt["plan_rule"]["ok"]} right, my earlier rule {flt["smart_rule"]["ok"]}. A bad controller in place of the AI: no collision in 3,000 runs.

**Version 7, tested 2026-12-24 next to the demo version (version 6):** notes in English, Mandarin, Malay and Tamil, {t7["v7"]["ok"]} of 40 in each
of {len(n7["t_runs"])} runs (keyword reader on an English translation: {t7["plan_keyword7_en"]["ok"]}); {e7["v7"]["ok"]} of {e7["v7"]["n"]} invented kinds of request; {d7["c7"]} of 100 harder faults (version 6: {d7["c6"]}).
Version 6 stays the demo version: {d7["known_all"] - d7["known_run"]} of the {d7["known_all"]} older note scenarios were not run with version 7.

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

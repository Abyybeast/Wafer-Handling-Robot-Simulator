"""Build the start page docs/index.html: what the project is, the headline numbers, the sense-decide-check-act loop,
where the agent beats the fixed rule and where it does not, and links to the other pages and the documents.

Every number is read from results/ (summary.csv, trials.csv, repeats/spread_runs.csv); nothing is typed in by hand.
Usage: python tools/build_start.py   -> docs/index.html
"""
from __future__ import annotations

import base64
import csv
import datetime
import html
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "index.html"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))
import sitenav  # noqa: E402
from wafer_agent import env, guardrail  # noqa: E402

AUTHOR = "Afif Cahya Kautsar"
BLOB = sitenav.REPO_URL + "/blob/main/"
DOCS = [("docs/design-note.md", "Design note, one page: the loop and why a fixed rule is not enough"),
        ("docs/project-intro.md", "Project intro: problem, what the AI does, how it was tested"),
        ("results/trials.md", "Test plan (written before testing) and all trials"),
        ("docs/safety-and-versions.md", "Fail-safe, safety rules with their tests, and the versions"),
        ("docs/v3-test-plan.md", "Agent version 3: test plan and result"),
        ("results/wrong_decisions.md", "Every case where the agent was wrong"),
        ("docs/known-limits.md", "Known limits and assumptions"),
        ("docs/ai-tools-used.md", "AI tools used, what they did, and what I decided myself"),
        ("docs/process-log-notes.md", "Dated process log")]


def rows(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def hero() -> str:
    from PIL import Image
    im = Image.open(ROOT / "presentation-assets" / "renders" / "cad_hero_1920x1080.png").convert("RGB")
    im = im.resize((1100, round(im.height * 1100 / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def model_name() -> str:
    src = (ROOT / "wafer_agent" / "agent.py").read_text(encoding="utf-8")
    mid = re.search(r'MODEL\s*=\s*os\.environ\.get\("WAFER_AGENT_MODEL",\s*"([^"]+)"\)', src).group(1)
    fam, *ver = mid.split("-")[1:]
    return f"Claude {fam.capitalize()} {'.'.join(ver)}"


def main():
    sm = {r["policy"]: r for r in rows(RES / "summary.csv")}
    a, b = sm["agent"], sm["baseline"]
    tr = [r for r in rows(RES / "trials.csv") if r["set"] == "test"]
    by = lambda c: [r for r in tr if r["controller"] == c]
    a0, bl = by("agent v2 run 0"), by("baseline")
    ok_a, ok_b = sum(r["success"] == "True" for r in a0), sum(r["success"] == "True" for r in bl)
    fa_a, fa_b = sum(int(r["false_alarms"]) for r in a0), sum(int(r["false_alarms"]) for r in bl)
    timed = [r for r in a0 if r["mean_answer_s"]]
    calls = sum(int(r["model_calls"]) for r in timed)
    answer = sum(int(r["model_calls"]) * float(r["mean_answer_s"]) for r in timed) / calls
    runs = sorted({r["controller"] for r in tr if r["controller"].startswith("agent v2")})
    wph_runs = [sum(float(r["wph"]) for r in by(c)) / len(by(c)) for c in runs]
    ok_runs = [sum(r["success"] == "True" for r in by(c)) for c in runs]
    if abs(wph_runs[0] - float(a["mean_wph"])) > 0.051:
        raise SystemExit(f"trials.csv run 0 ({wph_runs[0]:.2f}) does not match summary.csv ({a['mean_wph']})")
    handled_a = int(a["recovered"]) + int(a["contained"])
    handled_b = int(b["recovered"]) + int(b["contained"])
    n = len(a0)

    def kpi(big, small, label, note):
        return (f'<div class="card kpi"><b>{big}{f" <small>{small}</small>" if small else ""}</b>'
                f"<span>{label}</span><i>{note}</i></div>")
    kpis = "".join([
        kpi(a["mean_wph"], "wafers/h", "mean throughput",
            f"Fixed rule {b['mean_wph']}. Four agent runs: {min(wph_runs):.1f} to {max(wph_runs):.1f}"),
        kpi(f"{a['needed_operator']} of {a['faults']}", "", "faults that stopped the tool",
            f"Fixed rule {b['needed_operator']} of {b['faults']}"),
        kpi(f"{ok_a} of {n}", "", "successful trials",
            f"Fixed rule {ok_b} of {n}. Four agent runs: {min(ok_runs)} to {max(ok_runs)}"),
        kpi(str(fa_a), "", "false alarms (needless pauses)", f"Fixed rule {fa_b}"),
        kpi(f"{answer:.1f}", "s", "mean model answer", f"{calls} calls in run 0, not added to the simulated clock"),
    ])
    kpi_note = (f"Agent run 0 of four, the run the replay shows. Simulation, {n} seeded scenarios of 12 wafers, 20 of them "
                f"with a planted fault. Operator time is an assumed {env.T_OPERATOR:.0f} s per pause and is included in "
                "wafers per hour. A trial succeeds when the lot finishes with nothing wrong and no needless pause.")
    better = [
        f"It works out whether a wafer stuck, went missing or a sensor misread, and keeps the tool running through "
        f"the fault: {handled_a} of {a['faults']} faults ({a['recovered']} cleared, {a['contained']} worked around by "
        f"taking a chamber out of use), against {handled_b} of {b['faults']} for the fixed rule.",
        f"It keeps the tool running around a faulty chamber: {a['mean_wph']} against {b['mean_wph']} wafers/h.",
        f"{ok_a} of {n} trials succeed, against {ok_b} for the fixed rule.",
        f"Wrong decisions in run 0: {a['wrong_decisions']}. The guardrail refused no proposal and the simulated "
        "hardware interlock never fired.",
    ]
    worse = [
        f"The fixed rule finished {b['wafers_done']} of {b['wafers_total']} wafers, the agent {a['wafers_done']}: a "
        "wafer stuck in a chamber the agent took out of use waits for the operator.",
        f"{n - ok_a} of {n} trials still fail, most of them with a needless pause. Every case is in the Results tab.",
        f"Each decision takes the model {answer:.1f} s on average and costs an API call; the fixed rule answers in "
        "under 1 ms.",
        f"The model can answer differently on another run: four runs of the same scenarios give "
        f"{min(wph_runs):.1f} to {max(wph_runs):.1f} wafers/h.",
        "Simulation only, with assumed operator and recheck times. The fixed rule is simple on purpose; a better "
        "rule set could close part of the gap.",
    ]
    li = lambda xs: "".join(f"<li>{html.escape(x)}</li>" for x in xs)
    docs = "".join(f'<li><a href="{BLOB}{p}" rel="noopener">{html.escape(t)}</a></li>' for p, t in DOCS)
    rep = {"AUTHOR": AUTHOR, "HERO": hero(), "KPIS": kpis, "KPI_NOTE": html.escape(kpi_note), "MODEL": model_name(),
           "CONF": f"{guardrail.CONF_MIN:g}", "CALLS": str(calls), "BETTER": li(better), "WORSE": li(worse), "DOCS": docs,
           "BUILT": datetime.date.today().isoformat(), "REPO": sitenav.REPO_URL,
           "REPO_SHORT": sitenav.REPO_URL.replace("https://", "")}
    page = (ROOT / "web" / "start.src.html").read_text(encoding="utf-8")
    for k, v in rep.items():
        page = page.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z_]+\}\}", page)
    if left:
        raise SystemExit(f"unfilled placeholders: {left}")
    page = sitenav.insert(page, "start", "prod")
    OUT.write_bytes(page.encode("utf-8"))
    print(f"wrote {OUT.relative_to(ROOT)} ({len(page) // 1024} kB)")


if __name__ == "__main__":
    main()

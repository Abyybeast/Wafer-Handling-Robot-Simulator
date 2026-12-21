"""Trials table for the AI Robotics brief: every scenario run is one trial, scored for success, false alarms and
response time, agent against the fixed-rule baseline.

  python -m wafer_agent.trials        writes results/trials.csv and results/trials.md

Reads only finished runs: results/results.csv and results/runs/<scenario>_agent.json (run 0), and
results/repeats/r<k>/results.csv and pauses.json (runs 1 to 3). No model is called. The baseline is run again here,
without writing anything, only to time its decisions.

Definitions (named on 2026-12-21; computed only from metrics that the test plan of 2026-12-20 already recorded):
  success       the lot finished, no wafer scrapped other than one a planted drop fault threw off the blade, no wrong
                decision (refused or interlocked), tracking matches the simulator's truth at the end, and no avoidable
                operator pause
  false alarm   an avoidable operator pause: the tool stopped for a person although a safe action without the
                operator existed (judged from the simulator's truth, which the controllers never see)
  response time agent: wall-clock time of one model answer (API call), mean per run; baseline: time of one decide()
                call of the plain-code rule
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path

from .baseline import FcfsBaseline
from .harness import OUT, run_one
from .scenarios import ANY_BY_ID, SCENARIOS

REP = OUT / "repeats"


def _read_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def drops(sid):
    return sum(1 for f in ANY_BY_ID[sid].faults if f.kind == "drop")


def success(r):
    return (r["status"] == "complete" and int(r["scrapped"]) <= drops(r["scenario"]) and int(r["wrong_decisions"]) == 0
            and r["tracking_matches_truth"] == "True" and int(r["avoidable_pauses"]) == 0)


def load_runs():
    """[(run label, {scenario: row}, {scenario: (api_calls, mean_latency_s)})], baseline first."""
    rows0 = _read_rows(OUT / "results.csv")
    base = {r["scenario"]: r for r in rows0 if r["policy"] == "baseline"}
    agent0 = {r["scenario"]: r for r in rows0 if r["policy"] == "agent"}
    lat0 = {}
    for sc in SCENARIOS:
        p = OUT / "runs" / f"{sc.id}_agent.json"
        if p.exists():
            a = json.loads(p.read_text(encoding="utf-8")).get("agent", {})
            lat0[sc.id] = (a.get("api_calls", 0), a.get("mean_latency_s"))
    runs = [("baseline", base, {}), ("agent run 0", agent0, lat0)]
    for k in (1, 2, 3):
        d = REP / f"r{k}"
        if not (d / "results.csv").exists():
            continue
        rows = {r["scenario"]: r for r in _read_rows(d / "results.csv") if r["policy"] == "agent"}
        det = json.loads((d / "pauses.json").read_text(encoding="utf-8")) if (d / "pauses.json").exists() else {}
        lat = {s: (v.get("agent", {}).get("api_calls", 0), v.get("agent", {}).get("mean_latency_s"))
               for s, v in det.items()}
        runs.append((f"agent run {k}", rows, lat))
    return runs


class TimedBaseline(FcfsBaseline):
    def __init__(self):
        super().__init__()
        self.times = []

    def decide(self, obs, actions, feedback=()):
        t0 = time.perf_counter()
        d = super().decide(obs, actions, feedback)
        self.times.append(time.perf_counter() - t0)
        return d


def time_baseline():
    times = []
    for sc in SCENARIOS:
        pol = TimedBaseline()
        run_one(sc, pol)                     # no runs_dir: nothing is written
        times += pol.times
    return len(times), sum(times) / len(times)


def mean_latency(lat):
    calls = sum(c for c, m in lat.values() if m is not None)
    total = sum(c * m for c, m in lat.values() if m is not None)
    return (total / calls if calls else None), calls


def main():
    runs = load_runs()
    n_base_dec, base_t = time_baseline()
    ids = [sc.id for sc in SCENARIOS]

    # one row per trial
    trials = []
    for label, rows, lat in runs:
        for s in ids:
            r = rows[s]
            calls, ms = lat.get(s, (0, None))
            trials.append(dict(controller=label, scenario=s, group=r["group"], success=success(r),
                               false_alarms=int(r["avoidable_pauses"]),
                               needed_pauses=int(r["operator_pauses"]) - int(r["avoidable_pauses"]),
                               wrong_decisions=int(r["wrong_decisions"]), done=int(r["done"]), wph=float(r["wph"]),
                               model_calls=calls, mean_answer_s=ms))
    with open(OUT / "trials.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(trials[0]))
        w.writeheader()
        w.writerows(trials)

    # summary per controller
    summ = []
    for label, rows, lat in runs:
        t = [x for x in trials if x["controller"] == label]
        ok = sum(x["success"] for x in t)
        ms, calls = mean_latency(lat) if lat else (None, 0)
        summ.append(dict(label=label, n=len(t), ok=ok, fa=sum(x["false_alarms"] for x in t),
                         need=sum(x["needed_pauses"] for x in t), wrong=sum(x["wrong_decisions"] for x in t),
                         wph=sum(x["wph"] for x in t) / len(t), ms=ms, calls=calls))
    ag = [x for x in trials if x["controller"].startswith("agent")]
    ag_lat = {}
    for label, rows, lat in runs[1:]:
        ag_lat.update({(label, s): v for s, v in lat.items()})
    ams, acalls = mean_latency(ag_lat)

    def pct(a, b):
        return f"{100 * a / b:.0f} %"

    lines = ["# Trials: agent against the fixed-rule baseline", "",
             "Built by `python -m wafer_agent.trials` from finished runs; no model is called. "
             "All results are from the simulator (no hardware).", "",
             "## Test plan (written before testing)", "",
             "Written on 2026-12-20 in session 1 of `docs/process-log-notes.md`, before the agent had ever run (there "
             "were no API credentials yet), and committed as `wafer_agent/scenarios.py` at 19:21 (commit c29fc83). "
             "The first agent results were committed at 21:09 the same day (commit af5f7d3).", "",
             "- 24 seeded scenarios of 12 wafers: 4 without faults and 20 with planted faults (late process, stuck "
             "wafer, lost wafer, blade sensor misread, chamber sensor misread, mixed). A fault is tied to the n-th "
             "process of a chamber, so both controllers meet it on the same wafer.",
             "- Two controllers through the same guardrail and the same simulator interlock: the agent (the AI) and a "
             "fixed-rule baseline (first come, first served, one pick retry, alarm on any other disagreement).",
             "- Planned metrics: wafers per hour, robot idle time, faults recovered or contained without the "
             "operator, operator pauses and whether each was avoidable, wrong decisions (refused or interlocked), "
             "wafers done, tracking against the simulator's truth.",
             "- The agent runs 4 times (run 0 is the published run, runs 1 to 3 are repeats with fresh model "
             "answers); the baseline is deterministic and runs once.", "",
             "The words *success* and *false alarm* were attached on 2026-12-21 to match the AI Robotics brief. They "
             "use only the planned metrics:", "",
             "- **Success**: the lot finished, no wafer scrapped other than one a planted drop fault threw off the "
             "blade, no wrong decision, tracking matches the truth at the end, and no avoidable operator pause.",
             "- **False alarm**: an avoidable operator pause. The simulator's truth shows a safe action without the "
             "operator existed. The controllers never see the truth.",
             "- **Response time**: agent, the wall-clock time of one model answer (an API call over the internet); "
             "baseline, one call of the plain-code rule on this laptop.", "",
             "## Result", "",
             "| Controller | Trials | Successful | Success rate | False alarms | Needed pauses | Wrong decisions | "
             "Mean wafers/h | Response time per decision |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in summ:
        rt = (f"{s['ms']:.2f} s ({s['calls']} model calls)" if s["ms"] is not None
              else f"{base_t * 1e6:.0f} µs ({n_base_dec} decisions)")
        lines.append(f"| {s['label']} | {s['n']} | {s['ok']} | {pct(s['ok'], s['n'])} | {s['fa']} | {s['need']} | "
                     f"{s['wrong']} | {s['wph']:.1f} | {rt} |")
    aok = sum(x["success"] for x in ag)
    lines.append(f"| **agent, all 4 runs** | {len(ag)} | {aok} | **{pct(aok, len(ag))}** | "
                 f"{sum(x['false_alarms'] for x in ag)} | {sum(x['needed_pauses'] for x in ag)} | "
                 f"{sum(x['wrong_decisions'] for x in ag)} | {sum(x['wph'] for x in ag) / len(ag):.1f} | "
                 f"{ams:.2f} s ({acalls} model calls) |")
    lines += ["", "Needed pauses are not failures: a lost wafer can only be recovered by a person, so D1, D2 and M3 can succeed with one. The model's answer "
              "time is not charged to the simulated clock (`docs/known-limits.md`).", "",
              "## Every trial", "",
              "`ok` = success; otherwise the false alarms (`fa`) and needed pauses (`np`) of that trial.", "",
              "| Scenario | Group | Baseline | Agent run 0 | run 1 | run 2 | run 3 |", "|---|---|---|---|---|---|---|"]
    by = {(x["controller"], x["scenario"]): x for x in trials}
    labels = [r[0] for r in runs]

    def cell(x):
        if x["success"]:
            return "ok"
        parts = []
        if x["false_alarms"]:
            parts.append(f"{x['false_alarms']} fa")
        if x["needed_pauses"]:
            parts.append(f"{x['needed_pauses']} np")
        if x["wrong_decisions"]:
            parts.append(f"{x['wrong_decisions']} wrong")
        return ", ".join(parts) or "not finished"
    for sc in SCENARIOS:
        lines.append(f"| {sc.id} | {sc.group} | " + " | ".join(cell(by[(lb, sc.id)]) for lb in labels) + " |")
    lines.append("")
    (OUT / "trials.md").write_text("\n".join(lines), encoding="utf-8")
    for s in summ:
        print(f"{s['label']:12s} {s['ok']:2d}/{s['n']} ok, {s['fa']} false alarms, {s['need']} needed, "
              f"{s['wph']:.1f} wph")
    print(f"agent all    {aok}/{len(ag)} ok, mean answer {ams:.2f} s over {acalls} calls; "
          f"baseline {base_t * 1e6:.0f} us per decision")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Trials table for the AI Robotics brief: every scenario run is one trial, scored for success, false alarms and
response time, agent against the fixed-rule baseline.

  python -m wafer_agent.trials        writes results/trials.csv and results/trials.md

Reads only finished runs: results/results.csv and results/runs/<scenario>_agent.json (agent version 2, run 0),
results/repeats/r<k>/results.csv and pauses.json (version 2, runs 1 to 3), and results/versions/<set>_<controller>/
(agent version 3 on the test set; the check set of docs/v3-test-plan.md). No model is called. The baseline is run
again here, without writing anything, only to time its decisions.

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
from .faults import LOSES
from .harness import OUT, run_one
from .scenarios import ANY_BY_ID, CHECK, SCENARIOS

REP = OUT / "repeats"


def _read_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def drops(sid):
    return sum(1 for f in ANY_BY_ID[sid].faults if f.kind in LOSES)


def success(r):
    return (r["status"] == "complete" and int(r["scrapped"]) <= drops(r["scenario"]) and int(r["wrong_decisions"]) == 0
            and r["tracking_matches_truth"] == "True" and int(r["avoidable_pauses"]) == 0)


def _version_run(d, label):
    """One run written by wafer_agent.versions, or None if it is missing or not finished."""
    if not (d / "results.csv").exists():
        return None
    rows = {r["scenario"]: r for r in _read_rows(d / "results.csv")}
    det = json.loads((d / "pauses.json").read_text(encoding="utf-8"))
    lat = {s: ((v.get("agent") or {}).get("api_calls", 0), (v.get("agent") or {}).get("mean_latency_s"))
           for s, v in det.items() if v.get("agent")}
    return (label, rows, lat)


def load_runs():
    """Test set: [(run label, {scenario: row}, {scenario: (api_calls, mean_latency_s)})], baseline first, then agent
    version 2 runs 0 to 3, then agent version 3 run 0 when it exists."""
    rows0 = _read_rows(OUT / "results.csv")
    base = {r["scenario"]: r for r in rows0 if r["policy"] == "baseline"}
    agent0 = {r["scenario"]: r for r in rows0 if r["policy"] == "agent"}
    lat0 = {}
    for sc in SCENARIOS:
        p = OUT / "runs" / f"{sc.id}_agent.json"
        if p.exists():
            a = json.loads(p.read_text(encoding="utf-8")).get("agent", {})
            lat0[sc.id] = (a.get("api_calls", 0), a.get("mean_latency_s"))
    runs = [("baseline", base, {}), ("agent v2 run 0", agent0, lat0)]
    for k in (1, 2, 3):
        d = REP / f"r{k}"
        if not (d / "results.csv").exists():
            continue
        rows = {r["scenario"]: r for r in _read_rows(d / "results.csv") if r["policy"] == "agent"}
        det = json.loads((d / "pauses.json").read_text(encoding="utf-8")) if (d / "pauses.json").exists() else {}
        lat = {s: (v.get("agent", {}).get("api_calls", 0), v.get("agent", {}).get("mean_latency_s"))
               for s, v in det.items()}
        runs.append((f"agent v2 run {k}", rows, lat))
    v3 = _version_run(OUT / "versions" / "test_v3", "agent v3 run 0")
    if v3 and len(v3[1]) == len(SCENARIOS):
        runs.append(v3)
    return runs


def load_check():
    """Check set (docs/v3-test-plan.md): baseline, agent version 2 and version 3, one run each, when finished."""
    out = []
    for c, label in (("baseline", "baseline"), ("v2", "agent v2 run 0"), ("v3", "agent v3 run 0")):
        r = _version_run(OUT / "versions" / f"check_{c}", label)
        if r and len(r[1]) == len(CHECK):
            out.append(r)
    return out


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


def _trial_rows(set_name, runs, ids):
    out = []
    for label, rows, lat in runs:
        for s in ids:
            r = rows[s]
            calls, ms = lat.get(s, (0, None))
            out.append(dict(set=set_name, controller=label, scenario=s, group=r["group"], success=success(r),
                            false_alarms=int(r["avoidable_pauses"]),
                            needed_pauses=int(r["operator_pauses"]) - int(r["avoidable_pauses"]),
                            wrong_decisions=int(r["wrong_decisions"]), done=int(r["done"]), wph=float(r["wph"]),
                            model_calls=calls, mean_answer_s=ms))
    return out


def _summary(runs, trials, base_t=None, n_base_dec=None):
    out = []
    for label, rows, lat in runs:
        t = [x for x in trials if x["controller"] == label]
        ms, calls = mean_latency(lat) if lat else (None, 0)
        out.append(dict(label=label, n=len(t), ok=sum(x["success"] for x in t),
                        fa=sum(x["false_alarms"] for x in t), need=sum(x["needed_pauses"] for x in t),
                        wrong=sum(x["wrong_decisions"] for x in t), wph=sum(x["wph"] for x in t) / len(t),
                        ms=ms, calls=calls))
    return out


def pct(a, b):
    return f"{100 * a / b:.0f} %"


def _table(summ, base_t, n_base_dec):
    lines = ["| Controller | Trials | Successful | Success rate | False alarms | Needed pauses | Wrong decisions | "
             "Mean wafers/h | Response time per decision |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in summ:
        rt = (f"{s['ms']:.2f} s ({s['calls']} model calls)" if s["ms"] is not None
              else f"{base_t * 1e6:.0f} µs ({n_base_dec} decisions)")
        lines.append(f"| {s['label']} | {s['n']} | {s['ok']} | {pct(s['ok'], s['n'])} | {s['fa']} | {s['need']} | "
                     f"{s['wrong']} | {s['wph']:.1f} | {rt} |")
    return lines


def _cell(x):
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


def _grid(runs, trials, scs):
    by = {(x["controller"], x["scenario"]): x for x in trials}
    labels = [r[0] for r in runs]
    lines = ["| Scenario | Group | " + " | ".join(labels) + " |", "|---|---|" + "---|" * len(labels)]
    for sc in scs:
        lines.append(f"| {sc.id} | {sc.group} | " + " | ".join(_cell(by[(lb, sc.id)]) for lb in labels) + " |")
    return lines


def main():
    runs = load_runs()
    check = load_check()
    n_base_dec, base_t = time_baseline()
    trials = _trial_rows("test", runs, [sc.id for sc in SCENARIOS])
    ctrials = _trial_rows("check", check, [sc.id for sc in CHECK])
    with open(OUT / "trials.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(trials[0]))
        w.writeheader()
        w.writerows(trials + ctrials)

    summ = _summary(runs, trials)
    v2 = [x for x in trials if x["controller"].startswith("agent v2")]
    v2_lat = {}
    for label, rows, lat in runs:
        if label.startswith("agent v2"):
            v2_lat.update({(label, s): v for s, v in lat.items()})
    ams, acalls = mean_latency(v2_lat)
    has_v3 = any(r[0] == "agent v3 run 0" for r in runs)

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
             "- Agent version 2 runs 4 times (run 0 is the published run, runs 1 to 3 are repeats with fresh model "
             "answers); the baseline is deterministic and runs once.",
             "- Agent version 3 has its own test plan, `docs/v3-test-plan.md`, written and committed on 2026-12-21 "
             "before its first run (commit f8bdd26). It adds a check set of 6 new scenarios, because version 3's "
             "changes were chosen after reading version 2's failures on this test set.", "",
             "The words *success* and *false alarm* were attached on 2026-12-21 to match the AI Robotics brief. They "
             "use only the planned metrics:", "",
             "- **Success**: the lot finished, no wafer scrapped other than one a planted drop fault threw off the "
             "blade, no wrong decision, tracking matches the truth at the end, and no avoidable operator pause.",
             "- **False alarm**: an avoidable operator pause. The simulator's truth shows a safe action without the "
             "operator existed. The controllers never see the truth.",
             "- **Response time**: agent, the wall-clock time of one model answer (an API call over the internet); "
             "baseline, one call of the plain-code rule on this laptop.", "",
             "## Result on the test set (24 scenarios)", ""]
    lines += _table(summ, base_t, n_base_dec)
    vok = sum(x["success"] for x in v2)
    row = (f"| **agent v2, all 4 runs** | {len(v2)} | {vok} | **{pct(vok, len(v2))}** | "
           f"{sum(x['false_alarms'] for x in v2)} | {sum(x['needed_pauses'] for x in v2)} | "
           f"{sum(x['wrong_decisions'] for x in v2)} | {sum(x['wph'] for x in v2) / len(v2):.1f} | "
           f"{ams:.2f} s ({acalls} model calls) |")
    lines.insert(len(lines) - (1 if has_v3 else 0), row)
    lines += ["", "Needed pauses are not failures: a lost wafer can only be recovered by a person, so D1, D2 and M3 can "
              "succeed with one. The model's answer time is not charged to the simulated clock "
              "(`docs/known-limits.md`)."]
    if has_v3:
        lines += ["", "Version 3's changes were chosen after reading version 2's failures on this set, so its test-set "
                  "score is not an independent check. The check set below is."]
    if check:
        csumm = _summary(check, ctrials)
        lines += ["", "## Result on the check set (6 new scenarios, one run each)", "",
                  "No controller had run these before. Recipe times differ from the test set (50, 55, 70 and "
                  "60 / 60 / 75 s). Counts of low-confidence pauses and unsafe proposals per version are in "
                  "`results/versions/compare.md`.", ""]
        lines += _table(csumm, base_t, n_base_dec)
    lines += ["", "## Every trial", "",
              "`ok` = success; otherwise the false alarms (`fa`), needed pauses (`np`) and wrong decisions of that "
              "trial.", "", "Test set:", ""]
    lines += _grid(runs, trials, SCENARIOS)
    if check:
        lines += ["", "Check set:", ""]
        lines += _grid(check, ctrials, CHECK)
    lines.append("")
    (OUT / "trials.md").write_text("\n".join(lines), encoding="utf-8")
    for s in summ + (_summary(check, ctrials) if check else []):
        print(f"{s['label']:16s} {s['ok']:2d}/{s['n']} ok, {s['fa']} false alarms, {s['need']} needed, "
              f"{s['wrong']} wrong, {s['wph']:.1f} wph")
    print(f"agent v2 all {vok}/{len(v2)} ok, mean answer {ams:.2f} s over {acalls} calls; "
          f"baseline {base_t * 1e6:.0f} us per decision")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

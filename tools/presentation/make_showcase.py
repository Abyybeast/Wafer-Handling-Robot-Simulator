"""Data for the deployment showcase page (results/showcase/*.json). Reads the harness output, the parameter table
and the CAD design table; adds no model of its own. Every value carries a label: Simulation, Design or Estimate.

Usage: python tools/presentation/make_showcase.py [--run S2]
"""
import csv
import datetime
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad"))
import design  # noqa: E402

RES, OUT = ROOT / "results", ROOT / "results" / "showcase"
PARAMS = json.loads((ROOT / "wafer_sim" / "data" / "params.json").read_text(encoding="utf-8"))
PRM = {r["key"]: r for r in PARAMS["params"]}
D = design.D


def label(src):
    s = src.lower()
    return "Estimate" if s.startswith("estimate") else "Design"


def dims(group, keys=None, n=8):
    out = []
    for g, k, v, u, src in design.ROWS:
        if g == group and (keys is None or k in keys):
            out.append(dict(key=k, value=v, unit=u, label=label(src), source="cad/design.py: " + src))
    return out[:n] if keys is None else out


def equipment():
    r_st = PRM["r_st"]["value"]
    eq = [dict(tag="TC-01", name="Transfer chamber", role="Vacuum chamber that holds the robot; five facets, one slit valve per station",
               position_mm=dict(x=0, y=0, z=0, note="origin: robot axis, z = 0 on the chamber floor"), mesh=["transfer_chamber.stl", "slit_valve.stl"],
               dimensions=dims("transfer chamber")),
          dict(tag="RB-01", name="Wafer transfer robot", role="Single-arm two-link robot with one blade; moves every wafer between load locks and process chambers",
               position_mm=dict(x=0, y=0, z=0), mesh=["hub.stl", "upper_arm.stl", "forearm.stl", "wrist.stl", "blade.stl", "pads.stl", "drive.stl", "drive_z.stl", "theta1.stl", "theta2.stl", "bellows.stl"],
               mesh_note="arm meshes are exported in the display pose of the renders: facing PM2, wafer centre at 75 % of the station radius",
               dimensions=dims("robot", ("L1", "L2", "d_w", "r_ret", "r_st", "z_tp", "z_stroke")) + dims("end effector", n=4))]
    for s in PARAMS["stations"]:
        a = math.radians(s["angle_deg"])
        pm = s["kind"] == "PM"
        eq.append(dict(tag=s["name"], name=("Process chamber " if pm else "Load lock ") + s["name"],
                       role=("Runs one process on one wafer (parallel flow: any chamber can take any wafer)" if pm else
                             "Holds the wafers at the vacuum boundary: new wafers start here and processed wafers return to the same load lock"),
                       angle_deg=dict(value=s["angle_deg"], label="Design", source="wafer_sim/data/params.json: stations"),
                       position_mm=dict(x=round(r_st * math.cos(a), 1), y=round(r_st * math.sin(a), 1), z=0, label="Design",
                                        source="derived: r_st (cad/design.py) at the station angle; wafer centre at the station"),
                       mesh=(["pm_body.stl", "pm_chuck.stl", "pm_pins.stl"] if pm else ["ll_body.stl", "ll_cassette.stl"]),
                       mesh_note="one mesh file holds all chambers of this kind at their assembled positions",
                       dimensions=dims("process module" if pm else "load lock")))
    eq.append(dict(tag="WF", name="Wafer", role="300 mm silicon wafer, 12 per run in the test scenarios", mesh=["wafer_blade.stl", "wafer_PM1.stl", "wafer_PM3.stl"],
                   dimensions=dims("wafer", ("wafer_d", "wafer_t", "slot_pitch"))))
    return dict(note="Simulated tool. Dimensions are design values of this project's CAD model (cad/design.py), not a vendor tool. "
                     "Mesh files: presentation-assets/cad/*.stl, metres, assembled positions.", units="mm unless stated", modules=eq)


def runs(pol):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((RES / "runs").glob(f"*_{pol}.json"))]


def loc_name(st, loc):
    return st[loc[1]]["name"] if loc[0] in ("PM", "LL") else {"blade": "RB-01", "lost": "lost", "scrap": "removed by operator"}.get(loc[0], loc[0])


def streams():
    out = {}
    for pol in ("agent", "baseline"):
        rr = runs(pol)
        if not rr:
            continue
        cnt, hours = {}, sum(r["t_end"] for r in rr) / 3600
        for r in rr:
            last = {}
            for t, w, loc in r["events"]:
                nm = loc_name(r["stations"], loc)
                if nm == "RB-01":
                    continue
                if w in last and last[w] != nm:
                    cnt[(last[w], nm)] = cnt.get((last[w], nm), 0) + 1
                last[w] = nm
        out[pol] = dict(window=f"{len(rr)} runs, {hours * 3600:.0f} s of simulated tool time, 12 wafers per run", label="Simulation",
                        source="results/runs/*_%s.json (wafer events)" % pol,
                        streams=[dict(src=a, dst=b, wafers=n, rate_wafers_per_h=round(n / hours, 2)) for (a, b), n in sorted(cnt.items())])
    return dict(note="Every wafer path between modules; all transfers go through the robot RB-01.", policies=out)


def kpis():
    with open(RES / "summary.csv", newline="", encoding="utf-8") as fh:
        sm = {r["policy"]: r for r in csv.DictReader(fh)}
    ag = [r.get("agent") for r in runs("agent") if r.get("agent")]
    out = dict(test_window=dict(scenarios=24, wafers_per_run=12, seeds="fixed, wafer_agent/scenarios.py", generated=datetime.date.today().isoformat(),
                                command="python -m wafer_agent.harness", runs_per_scenario=1),
               label="Simulation", source="results/summary.csv, results/results.csv",
               assumptions=[dict(key="operator_time_per_pause_s", value=120, label="Estimate", source="wafer_agent/env.py T_OPERATOR; not measured"),
                            dict(key="model_answer_time", value="not on the simulated clock", label="Estimate", source="docs/known-limits.md")],
               policies={})
    for pol, r in sm.items():
        f = lambda k: float(r[k])
        out["policies"][pol] = dict(wafers_per_hour_mean=f("mean_wph"), wafers_per_hour_mean_no_fault=f("mean_wph_normal"), robot_idle_pct_mean=f("mean_robot_idle_pct"),
                                    wafers_done=int(f("wafers_done")), wafers_total=int(f("wafers_total")), faults_met=int(f("faults")),
                                    faults_recovered_without_operator=int(f("recovered")), faults_contained=int(f("contained")),
                                    faults_stopped_for_operator=int(f("needed_operator")), operator_pauses=int(f("operator_pauses")),
                                    avoidable_pauses=int(f("avoidable_pauses")), wrong_decisions=int(f("wrong_decisions")))
    sp = RES / "repeats" / "spread_runs.csv"
    if sp.exists():
        with open(sp, newline="", encoding="utf-8") as fh:
            rr = list(csv.DictReader(fh))
        keys = {"mean_wph": "wafers_per_hour_mean", "mean_wph_no_fault": "wafers_per_hour_mean_no_fault", "done": "wafers_done",
                "operator_pauses": "operator_pauses", "avoidable_pauses": "avoidable_pauses", "recovered": "faults_recovered_without_operator",
                "contained": "faults_contained", "needed_operator": "faults_stopped_for_operator", "wrong_decisions": "wrong_decisions"}
        out["agent_runs"] = dict(runs=len(rr), label="Simulation", source="results/repeats/spread_runs.csv (run 0 = results/summary.csv)",
                                 note="Same prompt and seeds, fresh model answers per run. Run 0 is the published run and the best of the runs on throughput.",
                                 **{v: dict(min=min(float(x[k]) for x in rr), max=max(float(x[k]) for x in rr), per_run=[float(x[k]) for x in rr]) for k, v in keys.items()})
    if ag:
        n = sum(a["api_calls"] for a in ag)
        out["agent_model"] = dict(model=ag[0]["model"], effort=ag[0]["effort"], api_calls=n,
                                  mean_answer_time_s=round(sum(a["mean_latency_s"] * a["api_calls"] for a in ag if a["mean_latency_s"]) / max(1, n), 2),
                                  label="Simulation", source="results/runs/*_agent.json (agent block), measured wall-clock time of the API calls")
    return out


def balances():
    """Wafer balance per module and for the whole tool, counted from the wafer events of every recorded run."""
    out = {}
    for pol in ("agent", "baseline"):
        rr = runs(pol)
        mod, tool = {}, dict(loaded=0, done=0, held_in_chamber=0, lost=0, not_started=0, on_blade=0)
        for r in rr:
            st = r["stations"]
            last, visited = {}, {}
            for t, w, loc in r["events"]:
                nm = loc_name(st, loc)
                if w not in last:
                    tool["loaded"] += 1
                    m = mod.setdefault(nm, dict(start=0, wafers_in=0, wafers_out=0, end=0))
                    m["start"] += 1
                else:
                    if last[w] != nm:
                        mod.setdefault(last[w], dict(start=0, wafers_in=0, wafers_out=0, end=0))["wafers_out"] += 1
                        mod.setdefault(nm, dict(start=0, wafers_in=0, wafers_out=0, end=0))["wafers_in"] += 1
                last[w] = nm
                if nm.startswith("PM"):
                    visited[w] = True
            for w, nm in last.items():
                mod[nm]["end"] += 1
                if nm.startswith("LL"):
                    tool["done" if visited.get(w) else "not_started"] += 1
                elif nm.startswith("PM"):
                    tool["held_in_chamber"] += 1
                elif nm == "RB-01":
                    tool["on_blade"] += 1
                else:
                    tool["lost"] += 1
            if sum(1 for w, nm in last.items() if nm.startswith("LL") and visited.get(w)) != r["metrics"]["done"]:
                raise SystemExit(f"balance: done count differs from the metrics in {r['scenario']['id']} {pol}")
        for m in mod.values():
            m["closure"] = m["start"] + m["wafers_in"] - m["wafers_out"] - m["end"]
        tool["closure"] = tool["loaded"] - tool["done"] - tool["held_in_chamber"] - tool["lost"] - tool["not_started"] - tool["on_blade"]
        out[pol] = dict(window=f"{len(rr)} runs, 12 wafers each", label="Simulation", source=f"results/runs/*_{pol}.json (wafer events)",
                        tool=tool, modules=mod)
    return dict(note="Balance of wafers, not of mass: start + in - out - end = 0 per module; loaded = done + held + lost + not started per tool. "
                     "'lost' is a wafer dropped from the blade and removed by the operator; 'held' waits in a chamber taken out of use.",
                tolerance=0, policies=out)


def prof_at(prof, tt):
    s = v = 0.0
    for T, a0, j in prof:
        dt = max(0.0, min(T, tt))
        s += v * dt + a0 * dt * dt / 2 + j * dt ** 3 / 6
        v += a0 * dt + j * dt * dt / 2
        tt -= T
        if tt <= 0:
            break
    return s


def timeseries(sc, pol="agent", dt=0.5):
    r = json.loads((RES / "runs" / f"{sc}_{pol}.json").read_text(encoding="utf-8"))
    G, segs, st = r["geom"], r["segments"], r["stations"]
    for g in segs:
        if g.get("prof"):
            g["total"] = prof_at(g["prof"], 1e9) or 1.0
    pm = [i for i, s in enumerate(st) if s["kind"] == "PM"]
    rows, k, phi, rad = [], 0, segs[0]["phi"], G["r_ret"]
    n = int(r["t_end"] / dt) + 1
    for i in range(n + 1):
        t = min(i * dt, r["t_end"])
        while k + 1 < len(segs) and segs[k + 1]["t0"] <= t:
            g = segs[k]                                   # finish the segment that just ended
            if g["kind"] == "rot":
                phi = g["phi"] + g["d"]
            k += 1
        g, tt = segs[k], t - segs[k]["t0"]
        f = min(1.0, abs(prof_at(g["prof"], tt)) / abs(g["total"])) if g.get("prof") else 0.0
        done = tt >= g["T"]
        p, rr = g["phi"], G["r_ret"]
        if g["kind"] == "rot":
            p = g["phi"] + g["d"] * (1.0 if done else f)
        elif g["kind"] == "ext":
            rr = (G["r_ret"] if g["d"] > 0 else G["r_st"]) + g["d"] * (1.0 if done else f)
        elif g["kind"] == "z":
            rr = G["r_st"]
        wl = {}
        for te, w, loc in r["events"]:
            if te <= t:
                wl[w] = loc_name(st, loc)
        mods = {}
        for idx in pm:
            cur = [x for x in r["pm_log"] if x[0] == idx and x[2] <= t]
            state = "idle"
            if cur:
                a = cur[-1]
                inside = wl.get(a[1]) == st[idx]["name"]
                state = "processing" if t < a[3] else ("complete" if inside else "idle")
            mods[st[idx]["name"]] = state
        rows.append([round(t, 2), round(math.degrees(p) % 360, 2), round(rr * 1000, 1), [wl.get(w) for w in range(r["scenario"]["n_wafers"])], [mods[st[i]["name"]] for i in pm]])
    dec = [dict(t=s["t0"], action=s["executed"], reason=s["reason"], source=s["source"], confidence=s["confidence"],
                refused=[b["action"] + " (" + b["rule"] + ")" for b in s["blocked"]]) for s in r["steps"]]
    return dict(label="Simulation", source=f"results/runs/{sc}_{pol}.json", scenario=r["scenario"], policy=pol, metrics=r["metrics"], faults=r["faults"],
                pauses=r["pauses"], events=r["log"], dt_s=dt, t_operator_s=120.0,
                slots=[next(loc[2] for _, w2, loc in r["events"] if w2 == w) for w in range(r["scenario"]["n_wafers"])],
                columns=["t_s", "robot_angle_deg", "wafer_centre_radius_mm", "wafer_location (index = wafer number)", "module_state " + str([st[i]["name"] for i in pm])],
                stations=[dict(name=s["name"], kind=s["kind"], angle_deg=round(math.degrees(s["angle"]), 1)) for s in st],
                samples=rows, decisions=dec)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sc = sys.argv[sys.argv.index("--run") + 1] if "--run" in sys.argv else "S2"
    for name, data in (("equipment", equipment()), ("streams", streams()), ("kpis", kpis()), ("balances", balances()), ("run_timeseries", timeseries(sc))):
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=None if name == "run_timeseries" else 1, separators=(",", ":") if name == "run_timeseries" else None), encoding="utf-8")
        print("wrote", name, (OUT / f"{name}.json").stat().st_size // 1024, "kB")

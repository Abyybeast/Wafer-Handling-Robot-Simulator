"""Build the deployment showcase page docs/showcase.html: the cluster tool in an illustrative fab bay, with the
project's own CAD meshes, one recorded agent run, the KPIs, wafer flows and balances of the test harness.

The page adds no model of its own. It reads:
  cad/mesh/parts.json                     FreeCAD meshes (metres, assembled positions; robot links in local frames)
  results/showcase/*.json                 equipment, streams, KPIs, balances, one run time series
                                          (python tools/presentation/make_showcase.py --run S3)
  results/results.csv, results/repeats/   per-scenario results, 4-run spread (python -m wafer_agent.repeat summary)
  results/showcase/verification.json      last test run (python tools/showcase/verify.py)
  wafer_sim/data/params.json              parameter table with sources
  tools/showcase/scene.json               illustrative context (bay, neighbouring boxes)

Usage: python tools/showcase/build_showcase.py   -> docs/showcase.html
"""
from __future__ import annotations

import base64
import csv
import datetime
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SHOW = ROOT / "results" / "showcase"
OUT = ROOT / "docs" / "showcase.html"
sys.path.insert(0, str(ROOT))

SKIP = ("drive_z", "theta1", "theta2", "sig_cables")       # inside the drive housing or thin signal cables: not visible
SCALE = 1e4                                                # metres -> int16 steps of 0.1 mm


def b64(a):
    """Base64 with a space after every 16 characters. atob() skips the spaces. Without them the mesh data held a run
    that GitHub push protection read as a Tencent Cloud Secret ID (AKID + 32 letters and digits, 2026-12-21)."""
    s = base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
    return " ".join(s[i:i + 16] for i in range(0, len(s), 16))


# key shapes that secret scanners flag; the built page must contain none (a real key never belongs in it either).
# "sk-an[t]-" is the Anthropic key prefix, bracketed so that a plain grep for that prefix in the repository stays empty.
KEY_SHAPES = re.compile(r"sk-an[t]-|AKID[A-Za-z0-9]{32}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|AIza[0-9A-Za-z_-]{35}")


def meshes():
    d = json.loads((ROOT / "cad" / "mesh" / "parts.json").read_text(encoding="utf-8"))
    meta = d.pop("_meta")
    out, tri = {}, 0
    for name, m in d.items():
        group = name.split("~")[0]
        if group in SKIP:
            continue
        v = np.asarray(m["v"], dtype=np.float64)
        f = np.asarray(m["f"], dtype=np.int64)
        if np.abs(v).max() * SCALE > 32767 or f.max() > 65535:
            raise SystemExit(f"mesh {name} does not fit the int16 / uint16 packing")
        out[name] = dict(v=b64(np.round(v * SCALE).astype("<i2")), f=b64(f.astype("<u2")), color=m["color"], group=group)
        tri += len(f) // 3
    meta = {k: meta[k] for k in ("z_tp_m", "L1_m", "L2_m", "d_w_m", "ll_slot_z_m")}
    return out, meta, tri


def read_csv(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def agent_facts():
    from wafer_agent import env, guardrail
    src = (ROOT / "wafer_agent" / "agent.py").read_text(encoding="utf-8")
    model = re.search(r'MODEL\s*=\s*os\.environ\.get\("WAFER_AGENT_MODEL",\s*"([^"]+)"\)', src)
    effort = re.search(r'EFFORT\s*=\s*os\.environ\.get\("WAFER_AGENT_EFFORT",\s*"([^"]+)"\)', src)
    rules = [dict(id="G0", text="An action that is not one of the listed actions is refused.")]
    doc = guardrail.__doc__
    for m in re.finditer(r"^\s+(G\d)\s+(.+?)(?=^\s+G\d\s|\Z)", doc.split("Rules:")[1], re.S | re.M):
        rules.append(dict(id=m.group(1), text=" ".join(m.group(2).split()).replace("CONF_MIN", f"{guardrail.CONF_MIN:g}")))
    return dict(model=model.group(1) if model else None, effort=effort.group(1) if effort else None, conf_min=guardrail.CONF_MIN,
                t_recheck_s=env.T_RECHECK, t_operator_s=env.T_OPERATOR, max_wait_s=env.MAX_WAIT, rules=rules)


def main():
    mesh, meta, tri = meshes()
    load = lambda n: json.loads((SHOW / f"{n}.json").read_text(encoding="utf-8"))
    res = read_csv(ROOT / "results" / "results.csv")
    keep = ("scenario", "group", "title", "policy", "wph", "done", "wafers", "faults", "recovered", "contained", "needed_operator",
            "operator_pauses", "avoidable_pauses", "wrong_decisions", "robot_idle_pct", "tracking_matches_truth")
    rep = ROOT / "results" / "repeats"
    ver = SHOW / "verification.json"
    data = dict(
        built=datetime.date.today().isoformat(), triangles=tri, mesh=mesh, meta=meta,
        equipment=load("equipment"), streams=load("streams"), kpis=load("kpis"), balances=load("balances"), ts=load("run_timeseries"),
        scene=json.loads((HERE / "scene.json").read_text(encoding="utf-8")),
        params=json.loads((ROOT / "wafer_sim" / "data" / "params.json").read_text(encoding="utf-8"))["params"],
        results=[{k: r.get(k, "") for k in keep} for r in res],
        spread=read_csv(rep / "spread.csv") if (rep / "spread.csv").exists() else [],
        spread_runs=read_csv(rep / "spread_runs.csv") if (rep / "spread_runs.csv").exists() else [],
        agent=agent_facts(),
        verification=json.loads(ver.read_text(encoding="utf-8")) if ver.exists() else None,
    )
    html = (HERE / "showcase.src.html").read_text(encoding="utf-8")
    js = (HERE / "showcase.js").read_text(encoding="utf-8")
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = html.replace("/*DATA*/", blob).replace("/*JS*/", js.replace("</script", "<\\/script"))
    sys.path.insert(0, str(ROOT / "web"))
    import sitenav
    html = sitenav.insert(html, "showcase", "prod")
    hit = KEY_SHAPES.search(html)
    if hit:
        raise SystemExit(f"the page holds a string shaped like a key at character {hit.start()}: {hit.group()[:12]}...")
    OUT.write_bytes(html.encode("utf-8"))   # LF line ends on every OS
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} kB, {tri} triangles in {len(mesh)} meshes)")


if __name__ == "__main__":
    main()

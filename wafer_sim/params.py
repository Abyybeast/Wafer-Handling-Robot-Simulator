"""Parameter table shared with the web simulator (wafer_sim/data/params.json).

Values in the JSON are in display units (mm, deg/s, ...). ``load()`` returns a dict in SI units, with the
derived quantities (wafer radius, mass, polar inertia) added. Select-type parameters stay strings.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

DATA = Path(__file__).with_name("data") / "params.json"


def table() -> dict:
    """The raw parameter table (rows with value, unit, ranges and source)."""
    with open(DATA, encoding="utf-8") as fh:
        return json.load(fh)


def rows() -> list[dict]:
    return table()["params"]


def stations() -> list[dict]:
    return table()["stations"]


G = table()["constants"]["g"]["value"]


def load(**overrides) -> dict:
    """Parameters in SI. ``overrides`` are given in display units, e.g. ``load(a_max=3.0, w_max=240)``."""
    P: dict = {}
    for r in rows():
        v = overrides.pop(r["key"], r["value"])
        if r.get("kind") == "select":
            if v not in r["options"]:
                raise ValueError(f"{r['key']}: {v!r} not in {r['options']}")
            P[r["key"]] = v
        else:
            lo, hi = r["phys"]
            if not lo <= float(v) <= hi:
                raise ValueError(f"{r['key']} = {v} {r['unit']} outside physical range [{lo}, {hi}]")
            P[r["key"]] = float(v) * r["scale"]
        if "start" in r:
            P[r["key"] + "_start"] = float(overrides.pop(r["key"] + "_start", r["start"]))
    if overrides:
        raise KeyError(f"unknown parameters: {sorted(overrides)}")
    derive(P)
    return P


def derive(P: dict) -> dict:
    """Derived quantities (source class 'derived')."""
    P["g"] = G
    P["R_w"] = P["wafer_d"] / 2.0
    P["m_w"] = P["si_rho"] * math.pi * P["R_w"] ** 2 * P["wafer_t"]          # m = rho * pi R^2 t
    P["I_w"] = 0.5 * P["m_w"] * P["R_w"] ** 2                                # thin disc about its axis
    P["mu_k"] = P["mu_s"] * P["mu_k_ratio"]
    P["stations"] = [dict(s, angle=math.radians(s["angle_deg"])) for s in stations()]
    return P

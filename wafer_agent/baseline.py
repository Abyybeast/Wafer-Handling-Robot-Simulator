"""Fixed-rule baseline with the same interface as the agent: decide(obs, actions, feedback) -> decision.

Rules, in this order:
  1. A wafer is unaccounted for or unidentified: ask the operator.
  2. Tracking and sensors disagree:
       - stuck pattern (blade tracked loaded but read empty, and the chamber just picked still reads present):
         read the sensors again, accept them, and retry the pick once per wafer;
       - anything else, or a second failure on the same wafer: ask the operator.
  3. Blade holds a processed wafer: return it to its load lock.
  4. Blade holds a new wafer: put it into the first free chamber (PM1, PM2, PM3).
  5. Blade empty: unload the chamber that finished first (first come, first served).
  6. Blade empty, a chamber free, a new wafer waiting: pick it (LL-A before LL-B).
  7. Otherwise wait.
"""
from __future__ import annotations


class FcfsBaseline:
    name = "baseline"

    def __init__(self):
        self.retries = {}       # (chamber, wafer) -> pick retries used
        self.done_at = {}       # chamber -> time it was first seen complete

    def _d(self, action, reason):
        return dict(action=action, reason=reason, confidence=1.0, source="rule")

    def decide(self, obs, actions, feedback=()):
        ids = [a["id"] for a in actions]
        ch = obs["chambers"]
        rb = obs["robot"]
        if obs["unaccounted_wafers"] or obs["unidentified_at"]:
            return self._d("ask_operator", "A wafer cannot be placed by tracking: alarm.")
        mm = obs["mismatches"]
        if mm:
            blade = next((m for m in mm if m["where"] == "blade"), None)
            stuck = [m for m in mm if m["where"] != "blade" and m["tracking"] is None and m["sensor"]]
            if blade and blade["tracking"] is not None and not blade["sensor"] and len(stuck) == 1 and len(mm) == 2:
                key = (stuck[0]["where"], blade["tracking"])
                if self.retries.get(key, 0) < 1:
                    if obs["rechecks_since_mismatch"] < 1:
                        return self._d("recheck", f"Pick at {key[0]} left the blade empty: read the sensors again.")
                    self.retries[key] = 1
                    return self._d("resync", f"Wafer {key[1]} is still in {key[0]}: retry the pick once.")
                return self._d("ask_operator", f"Wafer {key[1]} stuck in {key[0]} after one retry: alarm.")
            where = ", ".join(m["where"] for m in mm)
            return self._d("ask_operator", f"Tracking and sensors disagree at {where}: alarm.")
        free = [c["name"] for c in ch if c["online"] and c["tracked_wafer"] is None and not c["sensor_present"]
                and c["process"] == "idle"]
        b = rb["blade_tracked_wafer"]
        if b is not None:
            if rb["blade_wafer_processed"]:
                a = next(i for i in ids if i.startswith("place_ll:"))
                return self._d(a, f"Wafer {b} is processed: return it to its load lock.")
            if free:
                return self._d(f"place_pm:{free[0]}", f"{free[0]} is the first free chamber for wafer {b}.")
            return self._d("wait", "No free chamber for the wafer on the blade.")
        for c in ch:
            if c["online"] and c["process"] == "complete" and c["tracked_wafer"] is not None:
                self.done_at.setdefault((c["name"], c["tracked_wafer"]), obs["t"])
        ready = sorted((t, k[0]) for k, t in self.done_at.items()
                       if any(c["name"] == k[0] and c["online"] and c["tracked_wafer"] == k[1] and c["process"] == "complete"
                              for c in ch))
        if ready:
            return self._d(f"pick_pm:{ready[0][1]}", f"{ready[0][1]} finished first: unload it.")
        new = [i for i in ids if i.startswith("pick_ll:")]
        if new and free:
            return self._d(new[0], "A chamber is free: pick the next new wafer.")
        return self._d("wait", "Nothing to move: wait for a chamber.")

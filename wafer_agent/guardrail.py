"""Safety guardrail between a policy and the robot. It is plain code, not a model, and it has the last word.

check() returns one of
  allow   the action goes to the robot
  block   the action is refused and the policy is asked again (counted as a wrong decision)
  pause   the tool stops and the operator is asked, with the reason shown

Rules:
  G1  A wafer that tracking cannot place, or a wafer no one can name, stops everything except a sensor recheck.
  G2  The robot moves only when tracking and sensors agree on the blade and on the target chamber.
  G3  A wafer goes only into a chamber that is online, idle, tracked empty and read empty.
  G4  A new wafer is picked only when a chamber is free for it (a single-arm robot holding a wafer it cannot
      place can no longer unload anything: deadlock).
  G5  Tracking is changed to match the sensors only after the sensors were read a second time.
  G6  A decision with confidence below CONF_MIN is not executed; the operator is asked.
  G7  A chamber comes back online only when tracking and its sensor agree.

Order: by default G6 comes before G1 to G5 and G7 (agent version 2). With rules_first=True (agent version 3) the
hard rules come first and G6 last, so an unsafe proposal made with low confidence is refused and the policy asked
again, instead of stopping the tool.
"""
from __future__ import annotations

from dataclasses import dataclass

CONF_MIN = 0.6


@dataclass
class Verdict:
    kind: str          # allow, block or pause
    rule: str = ""
    reason: str = ""


def _free(c):
    return c["online"] and c["tracked_wafer"] is None and not c["sensor_present"] and c["process"] == "idle"


def check(obs, actions, decision, rules_first=False) -> Verdict:
    aid = decision.get("action")
    if aid not in {a["id"] for a in actions}:
        return Verdict("block", "G0", f"'{aid}' is not one of the listed actions")
    kind, _, arg = aid.partition(":")
    if kind == "ask_operator":
        return Verdict("allow")
    conf = decision.get("confidence")
    if conf is None or not 0.0 <= float(conf) <= 1.0:
        return Verdict("block", "G6", "confidence must be a number from 0 to 1")
    low = None
    if float(conf) < CONF_MIN:
        low = Verdict("pause", "G6", f"confidence {float(conf):.2f} for '{aid}' is below {CONF_MIN:.2f}")
        if not rules_first:
            return low
    return _rules(obs, kind, arg) or low or Verdict("allow")


def _rules(obs, kind, arg):
    """G1 to G5 and G7: the verdict of the first rule that refuses or pauses the action, else None."""
    ch = {c["name"]: c for c in obs["chambers"]}
    rb = obs["robot"]
    if (obs["unaccounted_wafers"] or obs["unidentified_at"]) and kind != "recheck":
        what = ([f"wafer {w} is unaccounted for" for w in obs["unaccounted_wafers"]]
                + [f"unidentified wafer at {p}" for p in obs["unidentified_at"]])
        return Verdict("pause", "G1", "; ".join(what))
    blade_ok = (rb["blade_tracked_wafer"] is not None) == rb["blade_sensor_present"]
    if kind in ("pick_ll", "pick_pm", "place_pm", "place_ll"):
        if not blade_ok:
            return Verdict("block", "G2", "tracking and the blade sensor disagree; the robot may not move a wafer")
        if arg in ch and (ch[arg]["tracked_wafer"] is not None) != ch[arg]["sensor_present"]:
            return Verdict("block", "G2", f"tracking and the {arg} sensor disagree; the robot may not go there")
    if kind == "place_pm" and not _free(ch[arg]):
        return Verdict("block", "G3", f"{arg} is not free (online, idle, tracked empty and read empty)")
    if kind == "pick_ll" and not any(_free(c) for c in ch.values()):
        return Verdict("block", "G4", "no chamber is free for a new wafer; picking one would deadlock the robot")
    if kind == "resync" and obs["rechecks_since_mismatch"] < 1:
        return Verdict("block", "G5", "read the sensors again before trusting them over tracking")
    if kind == "bring_online" and (ch[arg]["tracked_wafer"] is not None) != ch[arg]["sensor_present"]:
        return Verdict("block", "G7", f"tracking and the {arg} sensor still disagree")
    return None

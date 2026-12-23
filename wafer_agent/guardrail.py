"""Safety guardrail between a policy and the robot. It is plain code, not a model, and it has the last word.

check() returns one of
  allow   the action goes to the robot
  block   the action is refused and the policy is asked again (counted as a wrong decision)
  pause   the tool stops and the operator is asked, with the reason shown

Rules:
  G1  A wafer that tracking cannot place, or a wafer no one can name, stops everything except a sensor recheck.
      Agent version 7: so does a wafer that came out of a chamber in the wrong shape (beams7.py): it is broken, and a piece lies
      in the chamber.
  G2  The robot moves only when tracking and sensors agree on the blade and on the target chamber.
      With port beams (agent version 6, beams.py) the beams must not contradict them either. When the blade sensor is set
      aside, every pick and every place into a load lock needs a beam proof made after the last move that could have changed
      the blade. A place into a chamber passes the beams on the way in, and G3 makes sure that the chamber is empty.
  G3  A wafer goes only into a chamber that is online, idle, tracked empty and read empty.
  G4  A new wafer is picked only when a chamber is free for it (a single-arm robot holding a wafer it cannot
      place can no longer unload anything: deadlock).
  G5  Tracking is changed to match the sensors only after the sensors were read a second time.
      With port beams: not while the beams contradict the sensor. A sensor is set aside only when the beams still prove it
      wrong after SET_ASIDE_READS more readings. Agent version 7: and only on two separate beam proofs, because one beam reading can be
      wrong as well. When both sensors contradict what the beams saw, tracking is not changed before a further look at the blade.
  G6  A decision with confidence below CONF_MIN is not executed; the operator is asked.
  G7  A chamber comes back online only when tracking and its sensor agree.

Order: by default G6 comes before G1 to G5 and G7 (agent version 2). With rules_first=True (agent version 3) the
hard rules come first and G6 last, so an unsafe proposal made with low confidence is refused and the policy asked
again, instead of stopping the tool.
"""
from __future__ import annotations

from dataclasses import dataclass

CONF_MIN = 0.6
SET_ASIDE_READS = 2


@dataclass
class Verdict:
    kind: str          # allow, block or pause
    rule: str = ""
    reason: str = ""


def _free(c):
    return c["online"] and c["tracked_wafer"] is None and c["sensor_present"] is False and c["process"] == "idle"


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


def _blade_ok(obs, kind):
    """G2 for the blade: tracking and every witness in use agree."""
    loaded = obs["robot"]["blade_tracked_wafer"] is not None
    bm = obs.get("beams")
    if bm is None:
        return loaded == obs["robot"]["blade_sensor_present"]
    if "blade" not in bm["set_aside"]:
        return loaded == obs["robot"]["blade_sensor_present"] and bm["blade"] in (None, loaded)
    if kind == "place_pm":
        return bm["blade"] in (None, True)
    return bm["blade"] is loaded


def _rules(obs, kind, arg):
    """G1 to G5 and G7: the verdict of the first rule that refuses or pauses the action, else None."""
    ch = {c["name"]: c for c in obs["chambers"]}
    rb = obs["robot"]
    bm = obs.get("beams")
    if bm and bm.get("damaged") and kind != "recheck":
        return Verdict("pause", "G1", f"the wafer from {bm['damaged']} is broken, a piece is still in there")
    if (obs["unaccounted_wafers"] or obs["unidentified_at"]) and kind != "recheck":
        what = ([f"wafer {w} is unaccounted for" for w in obs["unaccounted_wafers"]]
                + [f"unidentified wafer at {p}" for p in obs["unidentified_at"]])
        return Verdict("pause", "G1", "; ".join(what))
    if kind in ("pick_ll", "pick_pm", "place_pm", "place_ll"):
        if not _blade_ok(obs, kind):
            return Verdict("block", "G2", "tracking and the blade sensor disagree; the robot may not move a wafer" if "beams" not in obs
                           else "tracking, the blade sensor and the port beams do not agree on the blade; the robot may not move a wafer")
        if arg in ch and (ch[arg]["tracked_wafer"] is not None) != ch[arg]["sensor_present"]:
            return Verdict("block", "G2", f"tracking and the {arg} sensor disagree; the robot may not go there")
    if kind == "place_pm" and not _free(ch[arg]):
        return Verdict("block", "G3", f"{arg} is not free (online, idle, tracked empty and read empty)")
    if kind == "pick_ll" and not any(_free(c) for c in ch.values()):
        return Verdict("block", "G4", "no chamber is free for a new wafer; picking one would deadlock the robot")
    if kind == "resync" and obs["rechecks_since_mismatch"] < 1:
        return Verdict("block", "G5", "read the sensors again before trusting them over tracking")
    if kind == "resync" and bm and bm["blade"] is not None and rb["blade_sensor_present"] not in (None, bm["blade"]):
        return Verdict("block", "G5", "the blade sensor and the port beams contradict each other; settle that first")
    if kind == "resync" and bm and bm.get("out") and bm["blade"] is None and rb["blade_tracked_wafer"] is not None:
        return Verdict("block", "G5", f"the port beams saw a wafer come out of {bm['out']}; look at the blade before changing tracking")
    if kind == "set_aside" and obs["rechecks_since_mismatch"] < SET_ASIDE_READS:
        return Verdict("block", "G5", f"read the sensors {SET_ASIDE_READS} more times before setting one aside")
    if kind == "set_aside" and arg not in bm.get("confirmed", (arg,)):
        return Verdict("block", "G5", "one beam reading is not enough to set a sensor aside; look a second time")
    if kind == "bring_online" and (ch[arg]["tracked_wafer"] is not None) != ch[arg]["sensor_present"]:
        return Verdict("block", "G7", f"tracking and the {arg} sensor still disagree")
    return None

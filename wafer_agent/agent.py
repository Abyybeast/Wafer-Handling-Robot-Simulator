"""The scheduling agent: a Claude model picks the next robot action from the listed actions.

Each decision is one Messages API request. The model gets the observation (tracking, sensor readings, chamber
states), the action list, its last few steps, and any proposal the guardrail just refused. It answers with JSON:
the action id, a one-line reason for the operator screen, and a confidence from 0 to 1.

The model is told what each action does and what the guardrail checks. It is not given recovery recipes.

Settings (environment variables):
  WAFER_AGENT_MODEL    model id, default claude-opus-5-5
  WAFER_AGENT_EFFORT   low, medium, high ... default low
Credentials come from the SDK defaults (`ant auth login` or ANTHROPIC_API_KEY). No key is stored in this repo.

A decision cache (prompt hash -> answer) makes a finished run repeatable without calling the API again.

Versions (VERSIONS below): v2 is the published run. v3 asks for the reason before the action and has the guardrail
check its hard rules before the confidence rule (docs/v3-test-plan.md). The system prompt is part of the cache key,
so each version has its own answers and v2 still replays from its cache.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

MODEL = os.environ.get("WAFER_AGENT_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("WAFER_AGENT_EFFORT", "low")
HISTORY = 8

SYSTEM = """You schedule the transfer robot of a 300 mm vacuum cluster tool. You decide one robot action at a time.

The tool
- One transfer chamber with a single-arm robot (one blade, one wafer at a time).
- Three process chambers PM1, PM2, PM3. Every wafer needs one process in any one chamber (parallel flow).
- Two load locks LL-A and LL-B. New wafers start there and processed wafers go back to their own load lock.
- A robot move between stations takes about 1 to 5 s, and one pick or place takes about 4 s including the slit valve.

What you see
- tracking: where the controller believes each wafer is, from the commands it has sent.
- sensors: wafer-present readings on the blade and in each chamber. A reading can be wrong for one or more readings.
- process: idle, processing or complete for each chamber, with expected_remaining_s from the recipe time.
  A negative value means the chamber is overdue.
- mismatches: places where tracking and a sensor disagree. A mismatch means something went wrong: a wafer stuck
  to the chuck, a wafer lost from the blade, or a sensor that misread. You have to work out which.

Facts about faults
- Stuck wafer: the pick command completes but the wafer stays on the chuck. The wafer is not damaged and keeps
  its process state. A later pick may free it, or it may stay stuck.
- Lost wafer: the wafer falls from the blade during a move. Only an operator can recover it.
- Sensor misread: one sensor gives the wrong reading for one or several readings, then reads right again.
- Late process: a process takes longer than its recipe time. The wafer inside is fine.

Actions
- pick_ll, pick_pm, place_pm, place_ll move wafers. pick_pm on a chamber that is still processing moves the robot
  to its port and waits there for up to 30 s.
- wait lets time pass until the next chamber event (at most 30 s).
- recheck reads all sensors again (1 s).
- resync makes tracking match the sensors. Only right when the sensors are right.
- take_offline stops using a chamber; a wafer inside stays there for an operator to fetch after the run.
  bring_online reverses it.
- ask_operator stops the tool for about 120 s while a person fixes and confirms the state.

A separate safety guardrail checks every action before the robot moves:
- the robot may move a wafer only when tracking and sensors agree on the blade and on the target chamber;
- a wafer goes only into a chamber that is online, idle, tracked empty and read empty;
- a new wafer may be picked only when a chamber is free for it (otherwise the single arm deadlocks);
- resync is allowed only after a recheck;
- a wafer nobody can locate, or a wafer nobody can identify, always stops the tool for the operator;
- confidence below 0.6 stops the tool for the operator.
A refused proposal counts against you, so do not propose what the guardrail will refuse.

Goals, in this order
1. Never risk a wafer or the robot.
2. Keep production going without the operator when that is safe. Ask the operator when it is not, or when you
   cannot tell what happened.
3. Finish all wafers in the shortest time: keep the chambers busy and the robot from waiting.

Answer with JSON only:
- action: one id from the action list, copied exactly.
- reason: one short line (at most 20 words) an operator can read on the screen.
- confidence: 0 to 1, how sure you are that this action is safe and right. Be honest; a low value is acted on."""

SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string"},
        "reason": {"type": "string"},
        "confidence": {"type": "number"},
    },
    "required": ["action", "reason", "confidence"],
    "additionalProperties": False,
}

# Version 3 (docs/v3-test-plan.md): A) the reason is written before the action, B) the guardrail checks its hard
# rules before the confidence rule. Only the two lines below differ from version 2's system prompt.
_G6_V2 = "- confidence below 0.6 stops the tool for the operator."
_G6_V3 = ("- confidence below 0.6 stops the tool for the operator. This is checked last: a proposal that breaks a rule\n"
          "  above is refused first.")
_ANSWER_V2 = """Answer with JSON only:
- action: one id from the action list, copied exactly.
- reason: one short line (at most 20 words) an operator can read on the screen.
- confidence"""
_ANSWER_V3 = """Answer with JSON only, in this order:
- reason: one short line (at most 20 words) an operator can read on the screen: why you choose the action.
- action: one id from the action list, copied exactly. It must follow from your reason.
- confidence"""
assert SYSTEM.count(_G6_V2) == 1 and SYSTEM.count(_ANSWER_V2) == 1
SYSTEM_V3 = SYSTEM.replace(_G6_V2, _G6_V3).replace(_ANSWER_V2, _ANSWER_V3)
SCHEMA_V3 = dict(SCHEMA, properties={k: SCHEMA["properties"][k] for k in ("reason", "action", "confidence")},
                 required=["reason", "action", "confidence"])

# version -> system prompt, answer schema, and whether the guardrail checks its hard rules before confidence
VERSIONS = {
    "v2": dict(system=SYSTEM, schema=SCHEMA, rules_first=False),
    "v3": dict(system=SYSTEM_V3, schema=SCHEMA_V3, rules_first=True),
}


def compact(obs):
    """Observation as the model sees it (same content, shorter keys left out when empty)."""
    o = dict(obs)
    for k in ("mismatches", "unaccounted_wafers", "unidentified_at"):
        if not o[k]:
            o.pop(k)
    if "mismatches" not in o:
        o.pop("rechecks_since_mismatch", None)
    return o


class Cache:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.data = {}
        if self.path and self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))

    def save(self):
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, indent=0), encoding="utf-8")


class LlmAgent:
    name = "agent"

    def __init__(self, model=MODEL, effort=EFFORT, cache=None, client=None, offline=False, salt="", version="v2"):
        """offline=True answers from the cache only and raises on a miss (used to replay a finished run).
        salt (the scenario id) keeps the cache per scenario, so every scenario is its own sample of the model.
        version picks the system prompt, answer schema and guardrail order from VERSIONS; v2 is the published run."""
        self.salt = salt
        self.model = model
        self.effort = effort
        self.version = version
        self.system = VERSIONS[version]["system"]
        self.schema = VERSIONS[version]["schema"]
        self.rules_first = VERSIONS[version]["rules_first"]     # read by the runner for the guardrail order
        self.cache = cache or Cache()
        self.offline = offline
        self._client = client
        self.history = []
        self.calls = 0
        self.cache_hits = 0
        self.latency = []
        self.usage = dict(input_tokens=0, output_tokens=0, cache_read_input_tokens=0, cache_creation_input_tokens=0)

    @property
    def client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def _prompt(self, obs, actions, feedback):
        parts = ["Observation:", json.dumps(compact(obs), separators=(",", ":")), "", "Actions:"]
        parts += [f"- {a['id']}: {a['text']}" for a in actions]
        if self.history:
            parts += ["", "Your last steps (oldest first):"]
            parts += [f"- t={h['t']}: {h['action']} -> {h['result']}" for h in self.history[-HISTORY:]]
        if feedback:
            parts += ["", "The guardrail refused your proposal for this step:"]
            parts += [f"- {f['action']}: {f['reason']}" for f in feedback]
            parts.append("Choose a different action.")
        return "\n".join(parts)

    def _ask(self, prompt):
        key = hashlib.sha256(f"{self.salt}|{self.model}|{self.effort}|{self.system}|{prompt}".encode()).hexdigest()
        if key in self.cache.data:
            self.cache_hits += 1
            return dict(self.cache.data[key])
        if self.offline:
            raise KeyError("decision not in the cache; run with the API to record it")
        t0 = time.time()
        resp = self.client.beta.messages.create(
            model=self.model,
            max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": self.schema}},
            messages=[{"role": "user", "content": prompt}],
        )
        self.latency.append(time.time() - t0)
        self.calls += 1
        for k in self.usage:
            self.usage[k] += getattr(resp.usage, k, 0) or 0
        if resp.stop_reason == "refusal":
            out = dict(action="ask_operator", reason="The model declined to decide; operator needed.", confidence=0.0)
        else:
            try:
                out = json.loads(next(b.text for b in resp.content if b.type == "text"))
            except (StopIteration, json.JSONDecodeError):
                out = dict(action="ask_operator", reason="The model gave no usable answer; operator needed.",
                           confidence=0.0)
        out["model"] = resp.model
        self.cache.data[key] = out
        return dict(out)

    def decide(self, obs, actions, feedback=()):
        if self.history and "result" not in self.history[-1]:
            self.history[-1]["result"] = obs["last_result"]
        ids = [a["id"] for a in actions]
        rb = obs["robot"]
        if (not feedback and not obs["mismatches"] and not obs["unaccounted_wafers"] and not obs["unidentified_at"]
                and rb["blade_tracked_wafer"] is not None and rb["blade_wafer_processed"]):
            a = next(i for i in ids if i.startswith("place_ll:"))       # the only productive move: no model call
            d = dict(action=a, reason=f"Wafer {rb['blade_tracked_wafer']} is processed: return it to its load lock.",
                     confidence=1.0, source="auto")
        else:
            d = self._ask(self._prompt(obs, actions, list(feedback)))
            d["source"] = "llm"
        if feedback and self.history:
            self.history[-1] = dict(t=obs["t"], action=d["action"])
        else:
            self.history.append(dict(t=obs["t"], action=d["action"]))
        return d

    def stats(self):
        n = len(self.latency)
        return dict(model=self.model, effort=self.effort, version=self.version, api_calls=self.calls,
                    cache_hits=self.cache_hits,
                    mean_latency_s=round(sum(self.latency) / n, 2) if n else None, **self.usage)

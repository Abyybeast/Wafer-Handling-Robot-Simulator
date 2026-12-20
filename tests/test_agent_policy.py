"""LLM agent wiring and the scenario set. The API is replaced by a stub: these tests check the plumbing (prompt,
JSON answer, cache, guardrail feedback), not the quality of a model's decisions. That is what the harness measures."""
import json
from types import SimpleNamespace

import pytest

from wafer_agent.agent import Cache, LlmAgent
from wafer_agent.baseline import FcfsBaseline
from wafer_agent.env import Env
from wafer_agent.harness import record, run_one
from wafer_agent.runner import run_episode
from wafer_agent.scenarios import SCENARIOS
from wafer_sim import params


class StubClient:
    """Stands in for anthropic.Anthropic(). `brain` maps (prompt text) -> decision dict."""

    def __init__(self, brain):
        self.brain = brain
        self.prompts = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        assert kw["output_config"]["format"]["type"] == "json_schema" and "thinking" not in kw
        prompt = kw["messages"][0]["content"]
        self.prompts.append(prompt)
        return SimpleNamespace(stop_reason="end_turn", model=kw["model"],
                               content=[SimpleNamespace(type="text", text=json.dumps(self.brain(prompt)))],
                               usage=SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0))


def follow_baseline():
    """A stub brain that answers what the baseline would, so a whole episode can run through LlmAgent."""
    base = FcfsBaseline()
    state = {}

    def brain(prompt):
        d = base.decide(state["obs"], state["actions"])
        return dict(action=d["action"], reason=d["reason"], confidence=0.9)
    return brain, state


def test_agent_runs_an_episode_through_the_stub(tmp_path):
    brain, state = follow_baseline()
    agent = LlmAgent(client=StubClient(brain), cache=Cache(tmp_path / "c.json"))
    orig = agent.decide

    def decide(obs, actions, feedback=()):
        state["obs"], state["actions"] = obs, actions
        return orig(obs, actions, feedback)
    agent.decide = decide
    env = Env(params.load(n_wafers=6, ll_cap=3))
    res = run_episode(env, agent)
    assert res["status"] == "complete" and res["metrics"]["done"] == 6
    src = [s["source"] for s in res["steps"]]
    assert src.count("auto") == 6 and "llm" in src          # the six returns to the load lock need no model call
    assert "Actions:" in agent._client.prompts[0] and "pick_ll:LL-A" in agent._client.prompts[0]
    assert "Your last steps" in agent._client.prompts[-1]
    agent.cache.save()
    assert json.loads((tmp_path / "c.json").read_text())


def test_cache_replays_without_the_api(tmp_path):
    brain, state = follow_baseline()
    cache = Cache(tmp_path / "c.json")

    def episode(agent):
        orig = agent.decide

        def decide(obs, actions, feedback=()):
            state["obs"], state["actions"] = obs, actions
            return orig(obs, actions, feedback)
        agent.decide = decide
        return run_episode(Env(params.load(n_wafers=6, ll_cap=3)), agent)
    first = episode(LlmAgent(client=StubClient(brain), cache=cache))
    again = LlmAgent(cache=cache, offline=True)
    second = episode(again)
    assert again.calls == 0 and again.cache_hits > 0
    assert [s["executed"] for s in first["steps"]] == [s["executed"] for s in second["steps"]]
    with pytest.raises(KeyError):
        LlmAgent(cache=Cache(), offline=True)._ask("never seen")


def test_blocked_proposal_is_fed_back_and_counted():
    seen = []

    def brain(prompt):
        seen.append(prompt)
        if "The guardrail refused" in prompt:
            return dict(action="pick_ll:LL-A", reason="pick a new wafer", confidence=0.9)
        return dict(action="resync", reason="bad idea", confidence=0.9) if "resync" in prompt else \
            dict(action="fly", reason="not a real action", confidence=0.9)
    agent = LlmAgent(client=StubClient(brain))
    env = Env(params.load(n_wafers=6, ll_cap=3))
    obs, actions = env.observe(), env.actions()
    from wafer_agent import guardrail
    d = agent.decide(obs, actions)
    v = guardrail.check(obs, actions, d)
    assert v.kind == "block" and v.rule == "G0"
    d = agent.decide(obs, actions, [dict(action=d["action"], rule=v.rule, reason=v.reason)])
    assert d["action"] == "pick_ll:LL-A" and "The guardrail refused" in seen[-1]


def test_low_confidence_pauses_for_the_operator():
    agent = LlmAgent(client=StubClient(lambda p: dict(action="pick_ll:LL-A", reason="not sure", confidence=0.2)))
    env = Env(params.load(n_wafers=6, ll_cap=3))
    res = run_episode(env, agent, max_steps=1)
    assert res["pauses"] and res["pauses"][0]["source"] == "guardrail" and "G6" in res["pauses"][0]["reason"]


def test_scenario_set():
    assert len(SCENARIOS) >= 20 and len({s.id for s in SCENARIOS}) == len(SCENARIOS)
    assert len({s.seed for s in SCENARIOS}) == len(SCENARIOS)
    assert sum(1 for s in SCENARIOS if s.group == "normal") >= 4


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s.id)
def test_baseline_finishes_every_scenario(sc):
    row, res = run_one(sc, FcfsBaseline())
    assert row["status"] == "complete" and row["tracking_matches_truth"] and row["wrong_decisions"] == 0
    assert row["faults"] == len(sc.faults), "every injected fault must trigger"
    assert row["done"] + row["scrapped"] + row["held"] == row["wafers"]
    json.dumps(record(sc, res, Env(sc.params(), sc.faults)))

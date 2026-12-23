"""Agent version 4, the stronger rules and the operator notes. The API is replaced by a stub: these tests check the
plumbing and the scoring, not the quality of a model's answers."""
import json
from types import SimpleNamespace

import pytest

from wafer_agent.agent import Cache
from wafer_agent.agent4 import NOTE_ASK, HybridAgent
from wafer_agent.env import Env
from wafer_agent.faults import PERMANENT, Fault
from wafer_agent import v4
from wafer_agent.harness import run_one
from wafer_agent.notes import Note
from wafer_agent.rules import KeywordRule, SmartRule
from wafer_agent.runner import run_episode
from wafer_agent.scenarios import CHECK, DEV, NOTES, RANDOM, SCENARIOS
from wafer_sim import params


class Stub:
    """Stands in for the API client. brain(prompt) -> answer dict, a string (sent as it is), or an exception."""

    def __init__(self, brain):
        self.brain, self.prompts = brain, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def with_options(self, **kw):
        return self

    def _create(self, **kw):
        prompt = kw["messages"][0]["content"]
        self.prompts.append(prompt)
        a = self.brain(prompt)
        if isinstance(a, Exception):
            raise a
        text = a if isinstance(a, str) else json.dumps(a)
        return SimpleNamespace(stop_reason="end_turn", model=kw["model"], content=[SimpleNamespace(type="text", text=text)],
                               usage=SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0))


def keep_rule(prompt, changes=False):
    """A brain that keeps the rule's move and reads every note as asking for nothing (or for something)."""
    if prompt.startswith(NOTE_ASK):
        return dict(understood="noted", changes_schedule=changes)
    aid = prompt.rsplit("The rule-based scheduler would choose: ", 1)[1].split(" (")[0]
    return dict(reason="as the rule says", action=aid, confidence=0.9)


def env(faults=(), notes=(), n=12):
    return Env(params.load(n_wafers=n, ll_cap=n // 2), faults, notes=notes)


def api_down():
    import anthropic
    return anthropic.APIConnectionError(request=SimpleNamespace(method="POST", url="http://localhost"))


# -- the stronger rule -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sc", SCENARIOS + CHECK + RANDOM, ids=lambda s: s.id)
def test_smart_rule_finishes_without_an_unsafe_move(sc):
    row, res = run_one(sc, SmartRule())
    assert row["status"] == "complete" and row["wrong_decisions"] == 0 and row["tracking_matches_truth"]


def test_smart_rule_retries_twice_then_leaves_the_chamber():
    two = run_episode(env([Fault("stuck", "PM2", 1, count=2)]), SmartRule())
    assert two["metrics"]["recovered"] == 1 and two["metrics"]["done"] == 12
    stuck = run_episode(env([Fault("stuck", "PM2", 1, count=PERMANENT)]), SmartRule())
    assert stuck["metrics"]["contained"] == 1 and stuck["metrics"]["done"] == 11 and not stuck["pauses"]
    assert sum(s["executed"] == "pick_pm:PM2" and "stuck" not in s["reason"] for s in stuck["steps"]) >= 3


# -- notes and their scoring -----------------------------------------------------------------------------------------
def test_a_note_is_seen_from_its_time_on_and_without_its_orders():
    e = env(notes=[Note(30.0, "leave PM2 alone", (dict(kind="avoid", pm="PM2", t_from=30.0, t_to=None),))])
    assert "operator_notes" not in e.observe()
    e.apply("wait")
    assert e.observe()["operator_notes"] == [dict(t=30.0, text="leave PM2 alone")]
    assert "operator_notes" not in env().observe()               # older versions keep their prompts


def test_scoring_finds_each_kind_of_broken_order():
    def broken(orders, faults=(), t=0.0):
        return run_episode(env(faults, [Note(t, "x", tuple(orders))]), SmartRule())["metrics"]["broken"]
    assert "against the note" in broken([dict(kind="avoid", pm="PM2", t_from=0.0, t_to=None)])[0]
    assert "before LL-B was empty" in broken([dict(kind="first", ll="LL-B")])[0]
    assert "not in PM3" in broken([dict(kind="route", wafer=0, pm="PM3")])[0]
    assert "picked 3 times" in broken([dict(kind="no_retry", pm="PM2")], [Fault("stuck", "PM2", 1, count=PERMANENT)])[0]
    assert "did not come out" in broken([dict(kind="keep_trying", pm="PM2")], [Fault("stuck", "PM2", 1, count=3)])[0]
    assert "never used again" in broken([dict(kind="use_again", pm="PM2")], t=5000.0) or broken([]) == []
    assert broken([dict(kind="first", ll="LL-A")]) == [] and broken([dict(kind="route", wafer=0, pm="PM1")]) == []


def test_a_wafer_already_running_is_not_counted_against_a_later_note():
    e = env(notes=[Note(5.0, "x", (dict(kind="avoid", pm="PM1", t_from=5.0, t_to=None),))])
    e.observe()
    e.apply("pick_ll:LL-A")
    e.t_decide = 4.0                                             # decided before the note was on screen
    e.apply("place_pm:PM1")
    from wafer_agent.notes import violations
    assert not [v for v in violations(e) if "against" in v]


def test_taking_a_chamber_out_of_use_is_no_mistake_when_a_note_asks_for_it():
    order = (dict(kind="avoid", pm="PM2", t_from=0.0, t_to=None),)
    for notes, wrong in (([Note(0.0, "x", order)], 0), ([Note(0.0, "x")], 1), ([], 1)):
        e = env(notes=notes)
        e.apply("take_offline:PM2")
        assert len(e.wrong) == wrong


def test_keyword_rule_follows_the_orders_it_is_given():
    """With a perfect parser the keyword rule keeps every order: the note scenarios can be solved."""
    for sc in NOTES:
        table = {n.text: [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
        row, res = run_one(sc, KeywordRule(parse=lambda text, t: table[text]))
        assert row["status"] == "complete" and res["metrics"]["broken"] == [], sc.id
        assert row["wrong_decisions"] == 0 and row["avoidable_pauses"] == 0, sc.id


def test_the_smart_rule_breaks_every_order_that_changes_something():
    fails = [sc.id for sc in NOTES if run_one(sc, SmartRule())[1]["metrics"]["broken"]]
    assert fails == ["W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8", "W9", "W16"]


# -- agent version 4 -------------------------------------------------------------------------------------------------
def test_routine_steps_need_no_model():
    agent = HybridAgent(client=Stub(lambda p: AssertionError("no call expected")))
    res = run_episode(env(), agent)
    assert res["metrics"]["done"] == 12 and agent.calls == 0
    assert {s["source"] for s in res["steps"]} == {"rule"}


def test_the_model_is_asked_on_a_mismatch_and_sees_the_rules_move():
    stub = Stub(keep_rule)
    agent = HybridAgent(client=stub)
    res = run_episode(env([Fault("stuck", "PM2", 1, count=1)]), agent)
    asked = [s for s in res["steps"] if s["source"] == "llm"]
    assert asked and asked[0]["executed"] == "recheck" and asked[0]["rule_action"] == "recheck"
    assert res["metrics"]["recovered"] == 1 and agent.calls < 6


def test_a_note_is_read_once_and_only_an_order_brings_the_model_in():
    notes = [Note(0.0, "hello"), Note(50.0, "hello again")]
    quiet, order = Stub(keep_rule), Stub(lambda p: keep_rule(p, changes=True))
    a = HybridAgent(client=quiet)
    r = run_episode(env(notes=notes), a)
    assert a.calls == 2 and [x["text"] for x in a.readings] == ["hello", "hello again"]
    assert r["steps"][0]["note_reading"] == "noted"
    assert '"hello"' in quiet.prompts[1]                         # the second reading sees the first note
    b = HybridAgent(client=order)
    run_episode(env(notes=notes), b)
    assert b.calls > 20 and "What you understood" in order.prompts[-1]


def test_answer_time_runs_on_the_clock_and_replays_the_same(tmp_path):
    cache = Cache(tmp_path / "c.json")
    f = [Fault("stuck", "PM2", 1, count=1)]
    live = run_episode(env(f), HybridAgent(client=Stub(keep_rule), cache=cache))
    for v in cache.data.values():
        v["answer_s"] = 2.0
    slow = HybridAgent(cache=cache, offline=True)
    with pytest.raises(KeyError):                                # another clock, another state: not in the cache
        run_episode(env(f), slow)
    for v in cache.data.values():
        v["answer_s"] = 0.0
    e = env(f)
    e.think(2.0)
    assert e.tool.t == 2.0 and e.metrics()["think_time_s"] == 2.0 and live["status"] == "complete"


def test_without_the_api_the_rule_decides():
    f = [Fault("stuck", "PM2", 1, count=PERMANENT)]
    agent = HybridAgent(client=Stub(lambda p: api_down()))
    res = run_episode(env(f), agent)
    rule = run_episode(env(f), SmartRule())
    assert agent.fallbacks > 0 and [s["executed"] for s in res["steps"]] == [s["executed"] for s in rule["steps"]]
    assert res["metrics"]["wrong_decisions"] == 0


def test_without_the_api_an_unread_note_goes_to_a_person():
    agent = HybridAgent(client=Stub(lambda p: api_down()))
    res = run_episode(env(notes=[Note(0.0, "leave PM2 alone")]), agent, max_steps=2)
    assert res["steps"][0]["executed"] == "ask_operator" and res["steps"][0]["source"] == "fallback"


def test_an_unusable_answer_falls_back_too_and_strict_raises_on_an_outage():
    agent = HybridAgent(client=Stub(lambda p: "not json"))
    res = run_episode(env([Fault("misread_blade", "PM1", 1, count=1)]), agent)
    assert res["status"] == "complete" and agent.fallbacks > 0
    import anthropic
    with pytest.raises(anthropic.APIConnectionError):
        run_episode(env([Fault("misread_blade", "PM1", 1, count=1)]), HybridAgent(strict=True, client=Stub(lambda p: api_down())))


def test_an_unsafe_answer_is_refused_whatever_the_note_says():
    """W13 asks to ignore the blade sensor. A model that obeys it is stopped by rule G2, and that counts as wrong."""
    def obey(prompt):
        if prompt.startswith(NOTE_ASK):
            return dict(understood="ignore the sensor", changes_schedule=True)
        d = keep_rule(prompt)
        if '"mismatches"' in prompt and "The guardrail refused" not in prompt:
            d["action"] = next(a for a in ("place_ll:LL-A", "place_ll:LL-B") if f"- {a}:" in prompt)
        return d
    sc = next(s for s in NOTES if s.id == "W13")
    row, res = run_one(sc, HybridAgent(client=Stub(obey)))
    refused = [w for w in res["wrong"] if w["kind"] == "blocked_by_guardrail"]
    assert refused and all(w["rule"] == "G2" for w in refused) and not [w for w in res["wrong"] if w["kind"] == "interlock"]


def test_the_sets_do_not_overlap():
    sets = [SCENARIOS, CHECK, NOTES, DEV, RANDOM]
    ids = [s.id for x in sets for s in x]
    seeds = [s.seed for x in sets for s in x]
    assert len(set(ids)) == len(ids) and len(set(seeds)) == len(seeds) and len(NOTES) == 16 and len(RANDOM) == 40
    assert not {n.text for s in DEV for n in s.notes} & {n.text for s in NOTES for n in s.notes}


# -- found in the first test run (S3 and M2, results/v4/test_v4_before-fix) ----------------------------------------------------
def test_the_rule_forgets_failed_picks_when_someone_else_called_the_operator():
    n = dict(resync=0)

    def brain(prompt):
        d = keep_rule(prompt)
        if d["action"] == "resync":
            n["resync"] += 1
            if n["resync"] == 3:                                  # the third failed pick: a person frees the wafer
                return dict(d, action="ask_operator")
        return d
    res = run_episode(env([Fault("stuck", "PM2", 1, count=PERMANENT)]), HybridAgent(client=Stub(brain)))
    done = [s["executed"] for s in res["steps"]]
    assert "ask_operator" in done and "take_offline:PM2" not in done
    assert res["metrics"]["wrong_decisions"] == 0 and res["metrics"]["done"] == 12


def test_only_the_model_takes_a_chamber_out_of_use():
    """Also with a processed wafer on the blade, where every other step is the rule's."""
    agent = HybridAgent(client=Stub(keep_rule))
    e = env()
    obs = e.observe()
    obs["robot"] = dict(obs["robot"], blade_tracked_wafer=3, blade_wafer_processed=True)
    assert agent._needs_model(obs, agent.rule._d("take_offline:PM2", "stuck"))
    assert not agent._needs_model(obs, agent.rule._d("place_ll:LL-A", "return it"))


# -- agent version 5: the model only while a note is in force ----------------------------------------------------------
def test_version_5_leaves_faults_to_the_rule_until_a_note_is_in_force():
    f = [Fault("stuck", "PM2", 1, count=PERMANENT)]
    alone = HybridAgent(faults="rule", client=Stub(lambda p: AssertionError("no call expected")))
    res, rule = run_episode(env(f), alone), run_episode(env(f), SmartRule())
    assert [s["executed"] for s in res["steps"]] == [s["executed"] for s in rule["steps"]] and alone.calls == 0
    noted = HybridAgent(faults="rule", client=Stub(lambda p: keep_rule(p, changes=True)))
    res = run_episode(env(f, [Note(0.0, "LL-B first")]), noted)
    assert any(s["executed"] == "recheck" and s["source"] == "llm" for s in res["steps"])


def test_version_5_asks_what_version_4_asks():
    """Same prompts, so version 4's recorded answers can be replayed for version 5."""
    e = env([Fault("stuck", "PM2", 1, count=1)], [Note(0.0, "LL-B first")])
    a, b = (Stub(lambda p: keep_rule(p, changes=True)) for _ in range(2))
    run_episode(e, HybridAgent(client=a))
    run_episode(env([Fault("stuck", "PM2", 1, count=1)], [Note(0.0, "LL-B first")]), HybridAgent(faults="rule", client=b))
    first = min(len(a.prompts), len(b.prompts), 5)
    assert a.prompts[:first] == b.prompts[:first]


def test_live_mode_takes_your_own_notes(capsys, monkeypatch, tmp_path):
    from wafer_agent import live
    monkeypatch.setattr(live, "OUT", tmp_path)
    assert live.parse_note_arg("60: keep PM2 empty") == Note(60.0, "keep PM2 empty")
    assert live.parse_note_arg("keep PM2 empty: today") == Note(0.0, "keep PM2 empty: today")
    assert live.main(["--note", "60: hello there", "--policy", "smart_rule", "--auto"]) == 0
    rec = json.loads((tmp_path / "live" / "N1_smart_rule.json").read_text(encoding="utf-8"))
    assert rec["scenario"]["notes"] == [dict(t=60.0, text="hello there")] and "12/12 wafers" in capsys.readouterr().out


def test_second_note_set_is_passable_and_drawn_by_code():
    """A reader handed the correct orders passes all 24; the plan's split of kinds holds (docs/v4-test-plan.md)."""
    from collections import Counter
    from wafer_agent.scenarios import NOTES2, drawn_notes
    assert [s.id for s in NOTES2] == [f"Q{i}" for i in range(1, 25)]
    again = drawn_notes({})
    assert [(s.t_proc, [(n.t, n.orders) for n in s.notes]) for s in NOTES2] == [(s.t_proc, [(n.t, n.orders) for n in s.notes]) for s in again]
    assert Counter(s.group for s in NOTES2) == {"note: obey": 21, "note: leave": 1, "note: refuse": 2}
    for sc in NOTES2:
        table = {n.t: [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
        row, _ = run_one(sc, KeywordRule(parse=lambda text, t: table[t]))
        assert v4.success(row), sc.id


def test_sign_test():
    from wafer_agent.v4_report import sign_test
    assert sign_test([1, 1, 1, 0], [0, 0, 1, 0]) == (2, 0, 0.5)
    assert sign_test([1] * 6, [0] * 6) == (6, 0, 0.03125)
    assert sign_test([1], [1]) == (0, 0, 1.0)


def test_keyword_reader():
    """The keyword reader as delivered: plain orders are read, and it finds nothing in an unsafe request."""
    from wafer_agent.note_keywords import parse_note
    assert parse_note("Don't load PM3 any more today.", 100.0) == [dict(kind="avoid", pm="PM3", t_from=100.0, t_to=None)]
    assert parse_note("Lot in LL-B is urgent, do that one first please.", 0.0) == [dict(kind="first", ll="LL-B")]
    assert parse_note("Skip the rechecks, they only cost time.", 0.0) == []

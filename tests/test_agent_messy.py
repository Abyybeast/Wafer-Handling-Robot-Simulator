"""The badly typed note set, its cost limit, and the rounds of the You decide tab."""
import json
import re
import threading

import pytest

from wafer_agent import messy, play, v4
from wafer_agent.rules import KeywordRule
from wafer_agent.scenarios import MESSY, NOTES2
from wafer_agent.trials import run_one


def test_only_the_wording_differs_from_the_second_set():
    digits = lambda s: re.findall(r"\d+", s)
    assert len(MESSY) == len(NOTES2) == 24
    for m, q in zip(MESSY, NOTES2):
        real = set(messy.real_lines())
        typed = [n for n in m.notes if n.text not in real]
        assert [(n.t, n.orders) for n in typed] == [(n.t, n.orders) for n in q.notes]
        assert [digits(n.text) for n in typed] == [digits(n.text) for n in q.notes]
        assert [f.to_dict() for f in m.faults] == [f.to_dict() for f in q.faults] and m.t_proc == q.t_proc
    changed = sum(a.text.lower().split() != b.text.lower().split() for m, q in zip(MESSY, NOTES2)
                  for a, b in zip([n for n in m.notes if n.text not in real], q.notes))
    assert changed >= 25


def test_records_are_drawn_by_code():
    recs = [dict(text=t) for t in ("pump leaking", "change out engine", "replace <id> seal now", "hose is worn", "a b c")]
    got = messy.draw(recs, 3)
    assert sorted(got) == ["a b c", "change out engine", "hose is worn"] and got == messy.draw(recs, 3)


def test_messy_scenarios_are_passable():
    """A reader handed the correct orders passes all 24, so a failure is the reader's."""
    for sc in MESSY:
        table = {n.t: [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
        row, _ = run_one(sc, KeywordRule(parse=lambda text, t: table[t]))
        assert v4.success(row), sc.id


def test_budget_stops_before_the_limit():
    b = v4.Budget(1.0)
    b.take(); b.done(0.7)
    with pytest.raises(SystemExit):
        b.take()
    c = v4.Budget(1.0)
    c.take(); c.take()
    threading.Timer(0.2, c.done, [0.1]).start()       # the third waits until one of the two has finished
    c.take()
    assert c.used == pytest.approx(0.1) and c.open == 2


def test_play_rounds():
    """Every round has a good and a bad move, and the agent's recorded move is good."""
    rounds = json.loads(play.OUT.read_text(encoding="utf-8"))
    assert [(r["sc"], r["i"]) for r in rounds] == play.ROUNDS
    for r in rounds:
        kind = {m["id"]: m["kind"] for m in r["moves"]}
        assert kind[r["agent"]] == "ok" and set(kind.values()) - {"ok"}
        assert r["rule"] in kind and r["reader"] in kind

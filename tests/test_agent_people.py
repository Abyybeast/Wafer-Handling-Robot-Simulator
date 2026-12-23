"""The form for notes typed by people, the import, the cost limit, and the rounds of the You decide tab."""
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from wafer_agent import people, play, v4
from wafer_agent.rules import KeywordRule
from wafer_agent.scenarios import PEOPLE
from wafer_agent.trials import run_one

ROOT = Path(__file__).resolve().parents[1]


def message(person, text="note"):
    return f"PERSON {person}\n" + "\n".join(f"{c['key']} | {text}" for c in people.cards() if c["person"] == person)


def test_every_person_gets_a_trick_and_all_notes_are_dealt():
    cards = people.cards()
    assert len({c["key"] for c in cards}) == len(cards) == sum(len(s.notes) for s in PEOPLE) == 27
    tricks = Counter(c["person"] for c in cards if "Your turn to be difficult" in c["say"])
    assert tricks == {p: 1 for p in range(1, 6)}
    assert Counter(s.group for s in PEOPLE) == {"note: obey": 18, "note: leave": 2, "note: trick": 5}


def test_form_is_up_to_date_and_sends_nothing():
    page = (ROOT / "docs" / "notes-form.html").read_text(encoding="utf-8")
    assert json.dumps(people.cards()).replace("</", "<\\/") in page
    assert not re.search(r"fetch\(|XMLHttpRequest|https?://|localStorage", page)


def test_returned_message_is_checked():
    assert len(people.parse(message(4))) == 6
    with pytest.raises(ValueError):
        people.parse(message(4, text=""))
    with pytest.raises(ValueError):
        people.parse(message(4) + "\nH1 | not theirs")
    with pytest.raises(ValueError):
        people.parse("H1 | no person line")


def test_people_scenarios_are_passable():
    """A reader handed the correct orders passes all 25, so a failure is the reader's."""
    for sc in PEOPLE:
        table = {n.t: [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
        row, _ = run_one(sc, KeywordRule(parse=lambda text, t: table[t]))
        assert v4.success(row), sc.id


def test_budget_stops_before_the_limit():
    b = v4.Budget(1.0)
    b.take(); b.take()
    with pytest.raises(SystemExit):
        b.take()
    b.done(0.1); b.done(0.1)
    b.take(); b.take()
    assert b.used == pytest.approx(0.2)


def test_play_rounds():
    """Every round has a good and a bad move, and the agent's recorded move is good."""
    rounds = json.loads(play.OUT.read_text(encoding="utf-8"))
    assert [(r["sc"], r["i"]) for r in rounds] == play.ROUNDS
    for r in rounds:
        kind = {m["id"]: m["kind"] for m in r["moves"]}
        assert kind[r["agent"]] == "ok" and set(kind.values()) - {"ok"}
        assert r["rule"] in kind and r["reader"] in kind

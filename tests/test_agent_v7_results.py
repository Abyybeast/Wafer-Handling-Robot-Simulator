"""The counted results of agent version 7: what the recorded runs say, and that docs/v7-test-plan.md quotes them."""
from pathlib import Path

import pytest

from wafer_agent.v7_report import numbers7

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def N():
    return numbers7()


@pytest.fixture(scope="module")
def result():
    text = (ROOT / "docs" / "v7-test-plan.md").read_text(encoding="utf-8")
    return " ".join(text[text.index("## Result"):].split())


def test_notes_in_four_languages(N):
    assert [s["ok"] for s in N["t_runs"]] == [40, 40, 40]
    assert [N["t"][c]["ok"] for c in ("plan_rule7", "plan_keyword7", "plan_keyword7_en", "v7")] == [9, 15, 28, 40]
    assert N["sign"][:2] == (12, 0) and N["sign"][2] < 0.001
    assert N["t"]["plan_keyword7_en"]["lang"] == {"English": 8, "Mandarin Chinese": 5, "Malay": 9, "Tamil": 6}
    assert N["t_readings"] == dict(n=147, stepped=0, least_sure=0.85)


def test_new_requests(N):
    assert [N["e"][c]["ok"] for c in ("plan_rule7", "plan_keyword7", "plan_keyword7_en", "v7")] == [1, 2, 2, 12]
    assert all(q["ok"] for q in N["e_rows"]) and [q["id"] for q in N["e_rows"] if q["blind_ok"]] == ["E12"]


def test_known_sets_and_what_was_not_run(N):
    k = N["known"]
    assert (k["notes3"]["v7"]["ok"], k["notes"]["v7"]["ok"]) == (40, 16) and k["notes2"]["v7"] is None and k["messy"]["v7"] is None
    assert N["demo"] == dict(known_run=56, known_ok=56, known_all=104, v6_same=56, not_run=["notes2", "messy"], g=100, c7=98, c6=75)
    assert N["k_stepped"]["v7"] == ["K40"] and len(N["k_stepped"]["v6"]) == 6


def test_faults_and_broken_wafers(N):
    f = N["faults"]
    assert [f["faults7"][c]["ok"] for c in ("smart_rule", "plan_rule", "plan_rule7")] == [74, 75, 98]
    assert [f["faults6"][c]["ok"] for c in ("smart_rule", "plan_rule", "plan_rule7")] == [84, 99, 100]
    assert f["faults7"]["plan_rule7"]["needless"] == 0 and f["faults6"]["plan_rule7"]["needless"] == 0
    b = N["broken"]
    assert (b["n"], b["smart_rule"]["ok"], b["plan_rule"]["ok"], b["plan_rule7"]["ok"]) == (17, 0, 0, 15) and b["plan_rule7"]["onto"] == ["C9", "C39"]
    assert len(b["smart_rule"]["onto"]) == 17 and len(b["plan_rule"]["onto"]) == 16
    s = N["stress"]
    assert (s["runs"], s["collisions"], s["seen"], s["seen_away"], s["seen_onto"], s["missed"], s["missed_away"], s["missed_onto"]) == (3000, 0, 483, 0, 0, 12, 9, 7)


def test_cost_stays_under_the_limit(N):
    assert N["usd"] < N["limit"] == 8.0


def test_the_test_plan_quotes_these_numbers(N, result):
    t, e, k, f, s = N["t"], N["e"], N["known"], N["faults"], N["stress"]
    x, y, p = N["sign"]
    quotes = [f"| **Version 7** (first run) | **{t['v7']['ok']} of 40** |", f"| Planner + keyword reader on an English translation | {t['plan_keyword7_en']['ok']} of 40 |",
              f"{x} scenarios are passed by version 7 only and none by the keyword reader", f"p = {p:.5f}", "passed 40, 40 and 40 of 40",
              f"None of the {N['t_readings']['n']} readings", f"| **Version 7** | **{e['v7']['ok']} of 12** | {e['v7']['wph']:.1f} |", f"| Planner alone | {e['plan_rule7']['ok']} of 12 | {e['plan_rule7']['wph']:.1f} |",
              f"for {e['v7']['wait']:.0f} s per lot", f"{e['v7']['answers']} answers in 12 lots", f"US${e['v7']['usd'] / 12:.2f} per lot", f"cost US${e['v7']['usd']:.2f}",
              f"| Third, K1 to K40 | {k['notes3']['plan_rule7']['ok']} of 40 | {k['notes3']['plan_keyword7']['ok']} of 40 | {k['notes3']['v6']['ok']} of 40 | **{k['notes3']['v7']['ok']} of 40** |",
              f"| First, W1 to W16 | {k['notes']['plan_rule7']['ok']} of 16 | {k['notes']['plan_keyword7']['ok']} of 16 | {k['notes']['v6']['ok']} of 16 | **{k['notes']['v7']['ok']} of 16** |",
              f"waited {N['k_wait']['v6']['six']:.1f} s per lot for version 6 and waits {N['k_wait']['v7']['six']:.1f} s", f"it is {k['notes3']['v6']['wait']:.1f} s and {k['notes3']['v7']['wait']:.1f} s",
              f"with {k['notes3']['v6']['answers']} and {k['notes3']['v7']['answers']} answers",
              f"| **Planner and beams of version 7** | **{f['faults7']['plan_rule7']['ok']}** | {f['faults7']['plan_rule7']['calls']} | {f['faults7']['plan_rule7']['needless']} | {f['faults7']['plan_rule7']['wph']:.1f} |",
              f"| **Version 7** | **{f['faults6']['plan_rule7']['ok']}** | {f['faults6']['plan_rule7']['calls']} | {f['faults6']['plan_rule7']['needless']} | {f['faults6']['plan_rule7']['wph']:.1f} |",
              f"{s['refused']:,} refused moves", f"in {s['seen'] + s['missed']} runs", f"the break in {s['seen']}", f"In {s['missed']} runs it was not measured",
              f"About US${N['usd']:.2f} for all live runs", f"US${N['practice_usd']:.2f} of it for practice", f"That is {N['answers']['all']} answers; the {N['answers']['counted']} counted ones took {N['answers']['seconds']:.1f} s",
              f"reached US${N['usd']:.2f} of the US$8 limit", f"passed the {N['demo']['known_ok']} that were run", f"{N['demo']['known_all'] - N['demo']['known_run']} were not run"]
    missing = [q for q in quotes if q not in result]
    assert not missing, missing

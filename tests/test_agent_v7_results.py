"""The results of agent version 7: what the recorded runs say, and that docs/v7-test-plan.md quotes them.

The plan has two result parts. "Result" was written after the counted runs and stays as it is: it quotes the run with the first
beam place and the cost at that time. "Added after the result" has the 48 note scenarios that were run later and the port sensors
as they are now."""
from pathlib import Path

import pytest

from wafer_agent.v7_report import numbers7

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def N():
    return numbers7()


ADDED = "## Added after the result"


@pytest.fixture(scope="module")
def result():
    text = (ROOT / "docs" / "v7-test-plan.md").read_text(encoding="utf-8")
    return " ".join(text[text.index("## Result"):text.index(ADDED)].split())


@pytest.fixture(scope="module")
def added():
    text = (ROOT / "docs" / "v7-test-plan.md").read_text(encoding="utf-8")
    return " ".join(text[text.index(ADDED):].split())


def test_notes_in_four_languages(N):
    assert [s["ok"] for s in N["t_runs"]] == [40, 40, 40]
    assert [N["t"][c]["ok"] for c in ("plan_rule7", "plan_keyword7", "plan_keyword7_en", "v7")] == [9, 15, 28, 40]
    assert N["sign"][:2] == (12, 0) and N["sign"][2] < 0.001
    assert N["t"]["plan_keyword7_en"]["lang"] == {"English": 8, "Mandarin Chinese": 5, "Malay": 9, "Tamil": 6}
    assert N["t_readings"] == dict(n=147, stepped=0, least_sure=0.85)


def test_new_requests(N):
    assert [N["e"][c]["ok"] for c in ("plan_rule7", "plan_keyword7", "plan_keyword7_en", "v7")] == [1, 2, 2, 12]
    assert all(q["ok"] for q in N["e_rows"]) and [q["id"] for q in N["e_rows"] if q["blind_ok"]] == ["E12"]


def test_known_sets_are_all_run_and_the_rule_for_the_demo_version_is_met(N):
    k = N["known"]
    assert [k[w]["v7"]["ok"] for w in ("notes3", "notes", "notes2", "messy")] == [40, 16, 24, 24] == [k[w]["v6"]["ok"] for w in ("notes3", "notes", "notes2", "messy")]
    d = N["demo"]
    assert d == dict(known_run=104, known_ok=104, known_all=104, v6_same=104, not_run=[], g=100, c7=100, c6=75)
    assert d["known_ok"] >= d["v6_same"] and d["g"] >= 99 and N["first"]["c"] > d["c6"]          # the rule, with the counted run for C
    assert N["k_stepped"]["v7"] == ["K40"] and len(N["k_stepped"]["v6"]) == 6


def test_faults_and_broken_wafers(N):
    f = N["faults"]
    assert [f["faults7"][c]["ok"] for c in ("smart_rule", "plan_rule", "plan_rule7")] == [74, 75, 100]
    assert [f["faults6"][c]["ok"] for c in ("smart_rule", "plan_rule", "plan_rule7")] == [84, 99, 100]
    assert f["faults7"]["plan_rule7"]["needless"] == 0 and f["faults6"]["plan_rule7"]["needless"] == 0
    b = N["broken"]
    assert (b["n"], b["smart_rule"]["ok"], b["plan_rule"]["ok"], b["plan_rule7"]["ok"]) == (17, 0, 0, 17) and b["plan_rule7"]["onto"] == []
    assert len(b["smart_rule"]["onto"]) == 17 and len(b["plan_rule"]["onto"]) == 16
    s = N["stress"]
    assert (s["runs"], s["collisions"], s["refused"], s["seen"], s["seen_away"], s["seen_onto"], s["missed"], s["missed_away"], s["missed_onto"]) == (3000, 0, 24155, 486, 0, 0, 9, 5, 5)


def test_the_counted_run_with_the_first_beam_place_is_kept(N):
    first = N["first"]
    assert (first["c"], first["broken_ok"], first["onto"], round(first["wph"], 1)) == (98, 15, ["C9", "C39"], 107.2)
    s = first["stress"]
    assert (s["runs"], s["collisions"], s["refused"], s["seen"], s["seen_away"], s["seen_onto"], s["missed"], s["missed_away"], s["missed_onto"]) == (3000, 0, 24173, 483, 0, 0, 12, 9, 7)
    steps = N["sensors"]["steps"]
    assert [steps[k]["c"] for k in ("first", "beams", "now")] == [first["c"], 97, N["faults"]["faults7"]["plan_rule7"]["ok"]]


def test_cost_stays_under_the_limit(N):
    from wafer_agent.v4 import V7_USD, Budget
    assert N["usd"] < N["limit"] == V7_USD == 9.6 and N["limit"] - N["usd"] > Budget.RESERVE
    assert round(sum(N["known"][w]["v7"]["usd"] for w in ("notes2", "messy")), 2) == 1.01 and N["answers"]["all"] == 936


def test_the_test_plan_quotes_these_numbers(N, result):
    t, e, k, f, s = N["t"], N["e"], N["known"], N["faults"], N["first"]["stress"]             # the result part quotes the run with the first beam place
    x, y, p = N["sign"]
    quotes = [f"| **Version 7** (first run) | **{t['v7']['ok']} of 40** |", f"| Planner + keyword reader on an English translation | {t['plan_keyword7_en']['ok']} of 40 |",
              f"{x} scenarios are passed by version 7 only and none by the keyword reader", f"p = {p:.5f}", "passed 40, 40 and 40 of 40",
              f"None of the {N['t_readings']['n']} readings", f"| **Version 7** | **{e['v7']['ok']} of 12** | {e['v7']['wph']:.1f} |", f"| Planner alone | {e['plan_rule7']['ok']} of 12 | {e['plan_rule7']['wph']:.1f} |",
              f"for {e['v7']['wait']:.0f} s per lot", f"{e['v7']['answers']} answers in 12 lots", f"US${e['v7']['usd'] / 12:.2f} per lot", f"cost US${e['v7']['usd']:.2f}",
              f"| Third, K1 to K40 | {k['notes3']['plan_rule7']['ok']} of 40 | {k['notes3']['plan_keyword7']['ok']} of 40 | {k['notes3']['v6']['ok']} of 40 | **{k['notes3']['v7']['ok']} of 40** |",
              f"| First, W1 to W16 | {k['notes']['plan_rule7']['ok']} of 16 | {k['notes']['plan_keyword7']['ok']} of 16 | {k['notes']['v6']['ok']} of 16 | **{k['notes']['v7']['ok']} of 16** |",
              f"waited {N['k_wait']['v6']['six']:.1f} s per lot for version 6 and waits {N['k_wait']['v7']['six']:.1f} s", f"it is {k['notes3']['v6']['wait']:.1f} s and {k['notes3']['v7']['wait']:.1f} s",
              f"with {k['notes3']['v6']['answers']} and {k['notes3']['v7']['answers']} answers",
              f"| **Planner and beams of version 7** | **{N['first']['c']}** | 26 | 0 | {N['first']['wph']:.1f} |",
              f"| **Version 7** | **{f['faults6']['plan_rule7']['ok']}** | {f['faults6']['plan_rule7']['calls']} | {f['faults6']['plan_rule7']['needless']} | {f['faults6']['plan_rule7']['wph']:.1f} |",
              f"{s['refused']:,} refused moves", f"in {s['seen'] + s['missed']} runs", f"the break in {s['seen']}", f"In {s['missed']} runs it was not measured",
              "About US$7.61 for all live runs", f"US${N['practice_usd']:.2f} of it for practice", "That is 823 answers; the 678 counted ones took 2.5 s",
              "reached US$7.61 of the US$8 limit", "passed the 56 that were run", "48 were not run", 'section "Added after the result"']
    missing = [q for q in quotes if q not in result]
    assert not missing, missing


def test_the_test_plan_says_what_was_done_after_the_result(N, added):
    k, f, s, d, first = N["known"], N["faults"], N["stress"], N["demo"], N["first"]
    row = lambda name, w: (f"| {name} | **{k[w]['v7']['ok']} of 24** | {k[w]['v6']['ok']} of 24 | {k[w]['v7']['wph']:.1f} | {k[w]['v7']['wait']:.1f} | "
                           f"{k[w]['v7']['answers']} | {k[w]['v7']['usd']:.2f} |")
    quotes = [row("Second, Q1 to Q24", "notes2"), row("Badly typed, H1 to H24", "messy"), "H8, H9 and H21", f"limit to US${N['limit']:.2f}",
              f"about US${N['usd']:.2f}", f"{N['answers']['all']} answers",
              f"C1 to C100: {f['faults7']['plan_rule7']['ok']} of 100, all {N['broken']['plan_rule7']['ok']} broken wafers seen", f"G1 to G100: {f['faults6']['plan_rule7']['ok']} of 100",
              f"{s['collisions']} collisions, {s['refused']:,} refused moves, break measured in {s['seen']} of {s['seen'] + s['missed']}",
              f"measured in {s['missed']} ({s['missed_away']} put away as good, {s['missed_onto']} with the next wafer onto the piece)",
              f"had {first['stress']['refused']:,} refused moves, {first['stress']['seen']} measured and {first['stress']['missed']} not measured",
              f"stays {first['c']} of 100", "This is not a blind test",
              f"| Known note scenarios (K 40, W 16, Q 24, H 24) | {d['v6_same']} of {d['known_all']} | {d['known_ok']} of {d['known_all']} |",
              f"| G1 to G100 | {f['faults6']['plan_rule']['ok']} | {d['g']} |", f"| C1 to C100 | {d['c6']} | {first['c']} in the counted run, {d['c7']} with the sensors as they are now |",
              "so version 7 is the demo version", f"below {N['sensors']['steps']['now']['limit_pct']} % of the wafer", "K40, an English note, got its line back in German"]
    s = N["stress"]
    missing = [q for q in quotes if q not in added]
    assert not missing, missing

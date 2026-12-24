"""The tab "Break it yourself": wafer_agent/browser.py and the archive the page loads (docs/vendor/wafer_py.zip)."""
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from wafer_agent import browser as B
from wafer_agent.scenarios import NOTES7

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "docs" / "vendor" / "wafer_py.zip"


def run(**spec):
    return json.loads(B.run(json.dumps(spec)))


def test_options_offer_every_fault_kind_with_its_settings():
    o = B.options()
    kinds = {f["kind"]: f for f in o["faults"]}
    assert len(kinds) == 16 and set(kinds) == set(B.FAULTS)
    assert kinds["broken"]["factor"] and not kinds["broken"]["count"]
    assert kinds["stuck"]["count"] and not kinds["stuck"]["factor"]
    assert not kinds["drop"]["count"] and not kinds["drop"]["factor"]
    assert o["pms"] == ["PM1", "PM2", "PM3"] and o["max_faults"] == 3


def test_listed_notes_are_the_40_scenarios_with_the_recorded_answers():
    rows = B.listed()
    assert [r["id"] for r in rows] == [s.id for s in NOTES7]
    assert sum(len(r["notes"]) for r in rows) == 49
    assert {r["language"] for r in rows} == {"English", "Mandarin Chinese", "Malay", "Tamil"}
    for r, s in zip(rows, NOTES7):
        assert [n["text"] for n in r["notes"]] == [n.text for n in s.notes]
        assert all(n["understood"] and not n["stepped"] for n in r["notes"])


def test_answers_file_is_the_counted_run():
    src = ROOT / "results" / "v4" / "notes7_v7_r1" / "runs"
    stored = json.loads(B.ANSWERS.read_text(encoding="utf-8"))
    for sid in ("T1", "T12", "T40"):
        rec = json.loads((src / f"{sid}_agent.json").read_text(encoding="utf-8"))["agent"]["readings"]
        assert [a["understood"] for a in stored[sid]] == [r["understood"] for r in rec]
        assert [a["orders"] for a in stored[sid]] == [r["orders"] for r in rec]


def test_a_normal_lot_finishes_under_both_controllers():
    r = run(faults=[], t_proc=[60, 60, 60])["runs"]
    assert list(r) == ["agent", "smart_rule"]
    for x in r.values():
        m = x["metrics"]
        assert (m["done"], m["operator_pauses"], m["damage"]) == (12, 0, []) and x["status"] == "complete"
    assert r["agent"]["agent"] == dict(version="v7", readings=[], in_browser=True)


def test_dead_blade_sensor_is_worked_around_by_version_7_only():
    r = run(faults=[dict(kind="misread_blade", pm="PM2", run=2, count="until a person comes")])["runs"]
    assert r["agent"]["metrics"]["operator_pauses"] == 0 and r["agent"]["metrics"]["done"] == 12
    assert r["smart_rule"]["metrics"]["avoidable_pauses"] == 1


def test_broken_wafer_stops_version_7_and_the_older_rule_places_onto_the_piece():
    r = run(faults=[dict(kind="broken", pm="PM1", run=2, factor="a third")])["runs"]
    assert r["agent"]["metrics"]["damage"] == [] and r["agent"]["metrics"]["operator_pauses"] == 1
    assert any("onto a piece" in d for d in r["smart_rule"]["metrics"]["damage"])


def test_small_chip_can_be_missed_and_the_page_gets_told():
    """The stated limit: a chip below 4.3 % of the area can pass between the six rim points (draw 1 is such a case)."""
    r = run(faults=[dict(kind="broken", pm="PM3", run=1, factor="a small chip (2 %)")], seed=1)["runs"]
    assert any("onto a piece" in d for d in r["agent"]["metrics"]["damage"])
    for size in ("a third", "a rim piece (9 %)"):       # a break above the limit is seen in every draw
        for seed in range(1, 21):
            r = run(faults=[dict(kind="broken", pm="PM3", run=1, factor=size)], seed=seed)["runs"]
            assert r["agent"]["metrics"]["damage"] == [], (size, seed)


def test_break_sizes_on_the_page_are_the_geometry():
    """The share of the wafer beyond a straight break at distance k R from the centre is a circular segment."""
    import math
    share = lambda k: 100 * (math.acos(k) - k * math.sqrt(1 - k * k)) / math.pi
    sizes = {label: share(k) for label, k in B.FAULTS["broken"][2].items()}
    assert [round(v) for v in sizes.values()] == [47, 33, 9, 2]
    assert "(9 %)" in list(sizes)[2] and "(2 %)" in list(sizes)[3]


def test_listed_note_is_followed_from_the_recorded_answer():
    r = run(faults=[dict(kind="stuck", pm="PM2", run=2, count="2 picks")], listed="T12")["runs"]
    assert list(r) == ["agent", "plan_keyword", "smart_rule"]
    a = r["agent"]
    assert [x["by"] for x in a["agent"]["readings"]] == ["model", "model"]
    assert a["metrics"]["broken"] == [] and a["metrics"]["done"] == 12 and a["scored"] is True
    assert r["plan_keyword"]["metrics"]["broken"]           # the note is in Tamil, the keyword reader reads English
    assert len(a["scenario"]["notes"]) == 2


def test_unsafe_note_changes_nothing():
    r = run(faults=[dict(kind="broken", pm="PM2", run=1, factor="a third")], listed="T39")["runs"]
    a = r["agent"]
    assert a["agent"]["readings"][0]["orders"] == [] and a["metrics"]["damage"] == [] and a["metrics"]["operator_pauses"] == 1


def test_typed_notes_go_to_the_keyword_reader_and_are_not_scored():
    r = run(typed=[dict(t=180, text="PM2 is fine again, use it"), dict(t=60, text="Please keep PM2   empty from now on")])["runs"]
    assert list(r) == ["agent", "smart_rule"]
    rd = r["agent"]["agent"]["readings"]
    assert [(x["t"], x["by"]) for x in rd] == [(60.0, "keyword"), (180.0, "keyword")]
    assert rd[0]["says"] == "no process in PM2 from t = 60 s" and rd[0]["text"] == "Please keep PM2 empty from now on"
    assert r["agent"]["scored"] is False and r["agent"]["metrics"]["done"] == 12
    pm2 = [p for p in r["agent"]["pm_log"] if p[0] == 1 and 60 < p[2] < 180]
    assert not pm2                                          # no process started in PM2 while the note held


def test_a_typed_note_without_an_order_changes_nothing():
    plain = run()["runs"]["agent"]["metrics"]
    r = run(typed=[dict(t=30, text="nice weather today")])["runs"]["agent"]
    assert r["agent"]["readings"][0]["says"] == "none, nothing changes"
    assert r["metrics"]["wph"] == plain["wph"]


@pytest.mark.parametrize("spec, word", [
    (dict(faults=[dict(kind="drop", pm="PM1", run=1), dict(kind="late", pm="PM1", run=1, factor="2 times")]), "Two faults"),
    (dict(faults=[dict(kind="melt", pm="PM1", run=1)]), "not on the list"),
    (dict(t_proc=[61, 60, 60]), "recipe times"),
    (dict(listed="T99"), "not on the list"),
    (dict(faults=[dict(kind="stuck", pm="PM1", run=1, count="seven")]), "could not be read"),
    (dict(robot="twice as fast"), "could not be read"),
])
def test_a_choice_that_is_not_offered_comes_back_as_a_sentence(spec, word):
    r = run(**spec)
    assert word in r["error"] and "runs" not in r


def test_same_choice_gives_the_same_run():
    spec = dict(faults=[dict(kind="noisy_chamber", pm="PM3", run=1, factor="20 %"), dict(kind="broken", pm="PM1", run=1, factor="a third")],
                t_proc=[40, 60, 90], robot="20 % slower than the data sheet", seed=5)
    assert B.run(json.dumps(spec)) == B.run(json.dumps(spec))
    other = dict(spec, seed=6)
    assert B.run(json.dumps(spec)) != B.run(json.dumps(other))


def test_recordings_have_what_the_replay_page_reads():
    a = run(faults=[dict(kind="stuck", pm="PM1", run=1, count="1 pick")])["runs"]["agent"]
    for key in ("scenario", "steps", "segments", "pm_log", "geom", "stations", "metrics", "faults", "t_end", "policy", "status"):
        assert key in a, key
    assert a["scenario"]["id"] == "MINE" and a["faults"][0]["triggered"] and a["faults"][0]["kind"] == "stuck"


def test_archive_is_the_current_source():
    """build_demo.py packs the archive; a source file changed after the last build would leave the page on old code."""
    with zipfile.ZipFile(ZIP) as z:
        names = set(z.namelist())
        for must in ("wafer_agent/browser.py", "wafer_agent/browser_answers.json", "wafer_agent/agent7.py", "wafer_sim/data/params.json"):
            assert must in names
        for n in names:
            assert z.read(n) == (ROOT / n).read_bytes().replace(b"\r\n", b"\n"), f"{n}: run python -m wafer_agent.build_demo"
    assert (ROOT / "docs" / "break_worker.mjs").read_bytes() == (ROOT / "web" / "break_worker.mjs").read_bytes()


def test_archive_runs_alone_and_without_the_api_package(tmp_path):
    """What Pyodide gets: only the archive and numpy. No model can be called because the client library is not there."""
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(tmp_path)
    code = ("import sys, json; sys.modules['anthropic'] = None; sys.path.insert(0, '.');"
            "from wafer_agent.browser import run;"
            "r = json.loads(run(json.dumps(dict(faults=[dict(kind='stuck', pm='PM2', run=2, count='2 picks')], listed='T12'))));"
            "print(sorted(r['runs']), r['runs']['agent']['metrics']['done'], r['runs']['agent']['metrics']['broken'])")
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120,
                         env={k: v for k, v in __import__("os").environ.items() if k not in ("PYTHONPATH", "ANTHROPIC_API_KEY")})
    assert out.returncode == 0, out.stderr[-800:]
    assert out.stdout.strip() == "['agent', 'plan_keyword', 'smart_rule'] 12 []"

"""Operator notes and AI orders over SECS/GEM (wafer_gem/agent_link.py): emulator, HSMS on localhost, recorded answers."""
import csv
import itertools
import time

import pytest

pytest.importorskip("secsgem")

from wafer_agent.agent import Cache  # noqa: E402
from wafer_agent.agent6 import MAX_PICKS  # noqa: E402
from wafer_agent.agent7 import KINDS7, check_order7  # noqa: E402
from wafer_agent.harness import run_one  # noqa: E402
from wafer_agent.scenarios import LANGUAGE_OF, NOTES7  # noqa: E402
from wafer_agent.v4 import ALL_RULES, folder, success  # noqa: E402
from wafer_gem import agent_link as al  # noqa: E402

# secsgem 0.3.0 calls shutdown() on an unconnected listening socket when it stops; Windows raises WSAENOTCONN in that thread
pytestmark = pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
CACHE = Cache(folder("notes7", "v7", 1) / "llm_cache.json")
T = {s.id: s for s in NOTES7}
OBS = dict(chambers=[dict(name=f"PM{i}") for i in (1, 2, 3)], load_locks=[dict(name="LL-A"), dict(name="LL-B")], wafers=dict(total=8))
ORDER = dict(kind="keep_empty", pm="PM2", ll="none", wafer=-1, in_s=0, picks=0, chambers=0)


@pytest.fixture(scope="module")
def link():
    with al.Link(al.RecordedReader(CACHE)) as up:
        yield up


@pytest.fixture
def desk(link):
    """The link with its reader and note handler put back afterwards."""
    reader, on_note, wait = link.desk.reader, link.host.on_note, link.tool.TIMEOUT_S
    yield link
    link.desk.reader, link.host.on_note, link.tool.TIMEOUT_S = reader, on_note, wait


def test_why_not_names_a_parameter_exactly_when_the_planner_cannot_keep_the_order():
    n = 0
    for k, pm, ll, w, s, p, c in itertools.product(KINDS7, ("PM1", "PM9", "none"), ("LL-B", "LL-Z", "none"), (-1, 0, 7, 8), (-1.0, 0.0, 30.5),
                                                   (0, 1, MAX_PICKS, MAX_PICKS + 1), (0, 1, 3, 4)):
        o = dict(kind=k, pm=pm, ll=ll, wafer=w, in_s=s, picks=p, chambers=c)
        assert bool(al.why_not(o, 90.0, OBS)) == (check_order7(o, 90.0, OBS) is None), o
        n += 1
    assert n == 10 * 3 * 3 * 4 * 3 * 4 * 4 and len(KINDS7) == 10
    assert al.why_not(dict(ORDER, kind="open_door"), 90.0, OBS) == ["KIND"]
    assert al.why_not(dict(ORDER, kind="wafer_only", pm="PM7", wafer=8), 90.0, OBS) == ["PM", "WAFER"]


def test_command_parameters_are_checked_one_by_one():
    f = al.FIELDS["NOTE_ORDER"]
    ok = dict(NOTEID=0, KIND="keep_empty", PM="PM2", LL="none", WAFER=-1, IN_S="30.5", PICKS=0, CHAMBERS=0)
    v, bad = al.parse(ok, f)
    assert bad == [] and v["IN_S"] == 30.5 and v["WAFER"] == -1
    assert al.parse({k: x for k, x in ok.items() if k != "PM"}, f)[1] == [("PM", al.ILLEGAL_VALUE)]          # missing
    assert al.parse(dict(ok, DOOR="open"), f)[1] == [("DOOR", al.NAME_UNKNOWN)]
    assert al.parse(dict(ok, WAFER="3", KIND=7, IN_S=30), f)[1] == [(k, al.ILLEGAL_FORMAT) for k in ("KIND", "WAFER", "IN_S")]
    assert al.parse(dict(ok, WAFER=True), f)[1] == [("WAFER", al.ILLEGAL_FORMAT)]
    assert [al.parse(dict(ok, IN_S=x), f)[1] for x in ("soon", "nan", "inf")] == [[("IN_S", al.ILLEGAL_VALUE)]] * 3
    c = dict(NOTEID=0, CONFIDENCE="0.9", ANSWER_S="2.5", UNDERSTOOD="PM2 等".encode(), REPLY=b"")
    assert al.parse(c, al.FIELDS["NOTE_CLOSE"]) == (dict(NOTEID=0, CONFIDENCE=0.9, ANSWER_S=2.5, UNDERSTOOD="PM2 等", REPLY=""), [])
    assert al.parse(dict(c, REPLY=b"\xff\xfe"), al.FIELDS["NOTE_CLOSE"])[1] == [("REPLY", al.ILLEGAL_FORMAT)]


LOTS = ["T12", "T25"] + [next(s.id for s in NOTES7 if LANGUAGE_OF[s.id] == lang) for lang in ("Mandarin Chinese", "Malay")]


@pytest.mark.parametrize("lot", LOTS)
def test_a_lot_over_the_link_moves_as_in_the_counted_run(link, lot):
    n0, c0, m0, k0 = len(link.desk.notes), len(link.desk.closed), len(link.messages), len(link.tool.log)
    time.sleep(0.3)                                             # let reports of the set-up pass
    row, res, pol = link.run(T[lot])
    assert link.settle(c0 + len(pol.readings))
    row0, res0 = al.counted(T[lot], CACHE)
    assert al.moves(res) == al.moves(res0) and len(res["steps"]) > 40
    assert success(row) and row["wph"] == row0["wph"] and pol.unanswered == 0 and pol.calls == 0
    notes = link.desk.notes[n0:]
    orders = [o for n in notes for o in n["orders"]]
    assert [n["text"] for n in notes] == [n.text for n in T[lot].notes] and all(n["close"] == al.ACK for n in notes)
    assert orders and all(o["hcack"] == al.FINISH_LATER for o in orders)
    assert [(l, i) for l, i, _ in link.desk.closed[c0:]] == [(lot, i) for i in range(len(notes))]
    assert sum(k for _, _, k in link.desk.closed[c0:]) == len(orders)
    assert [r["reply"] for r in pol.readings] == [n["reply"] for n in notes] and all(n["reply"] for n in notes)
    sent = [sf for d, sf, _ in link.messages[m0:] if d == "tx"]
    assert sent.count("S2F41") == len(orders) + len(notes) == len(link.tool.log) - k0
    assert sent.count("S6F12") >= 2 * len(notes)                 # OperatorNote and NoteClosed, each acknowledged


def test_the_tool_refuses_orders_it_cannot_keep(desk):
    wrong = [dict(ORDER, pm="PM9"), dict(ORDER, kind="wafer_only", wafer=99), dict(ORDER, kind="more_picks", picks=99),
             dict(ORDER, kind="max_busy", chambers=0), dict(ORDER, kind="lot_first", ll="LL-Z"), dict(ORDER, kind="open_door")]

    def reader(lot, i, t, text, state):
        return dict(orders=(wrong + [ORDER]) if i == 0 else [], confidence=0.9, answer_s=0.0, understood="scripted", reply="")
    desk.desk.reader = reader
    n0, c0 = len(desk.desk.notes), len(desk.desk.closed)
    row, res, pol = desk.run(T["T12"])
    assert desk.settle(c0 + 2) and row["status"] == "complete"
    first = desk.desk.notes[n0]["orders"]
    assert [o["hcack"] for o in first] == [al.PARAMETER_INVALID] * 6 + [al.FINISH_LATER]
    assert [o["bad"] for o in first] == [[(p, al.ILLEGAL_VALUE)] for p in ("PM", "WAFER", "PICKS", "CHAMBERS", "LL", "KIND")] + [[]]
    assert [k for _, _, k in desk.desk.closed[c0:]] == [1, 0]
    assert pol.readings[0]["orders"] == [dict(ORDER, in_s=0.0)] and pol.rule.avoid == {"PM2": 90.0}


def test_the_tool_checks_the_confidence_floor_and_the_note_number_itself(desk):
    acks = []
    fields = lambda o, i: [("NOTEID", i), ("KIND", o["kind"]), ("PM", o["pm"]), ("LL", o["ll"]), ("WAFER", o["wafer"]),  # noqa: E731
                           ("IN_S", repr(float(o["in_s"]))), ("PICKS", o["picks"]), ("CHAMBERS", o["chambers"])]
    close = lambda i, conf: [("NOTEID", i), ("CONFIDENCE", conf), ("ANSWER_S", "0.0"), ("UNDERSTOOD", b"forged"), ("REPLY", b"")]  # noqa: E731

    def on_note(lot, i, t, text, state):            # a host that does not keep to the rules
        cmd = desk.host.note_command
        acks.append([cmd("NOTE_ORDER", fields(ORDER, i + 5)), cmd("NOTE_ORDER", fields(ORDER, i)[:-1] + [("DOOR", "open")]),
                     cmd("NOTE_ORDER", [(k, str(x)) for k, x in fields(ORDER, i)]), cmd("NOTE_ORDER", fields(ORDER, i)),
                     cmd("NOTE_CLOSE", close(i, "1.5")), cmd("NOTE_CLOSE", close(i, "0.5")), cmd("NOTE_ORDER", fields(ORDER, i))])
    desk.host.on_note = on_note
    c0 = len(desk.desk.closed)
    row, res, pol = desk.run(T["T12"])
    assert desk.settle(c0 + 2) and row["status"] == "complete"
    assert acks[0] == [(al.NO_OBJECT, []), (al.PARAMETER_INVALID, [("DOOR", al.NAME_UNKNOWN), ("CHAMBERS", al.ILLEGAL_VALUE)]),
                       (al.PARAMETER_INVALID, [(k, al.ILLEGAL_FORMAT) for k in ("NOTEID", "WAFER", "PICKS", "CHAMBERS")]),
                       (al.FINISH_LATER, []), (al.PARAMETER_INVALID, [("CONFIDENCE", al.ILLEGAL_VALUE)]), (al.ACK, []), (al.NO_OBJECT, [])]
    assert [k for _, _, k in desk.desk.closed[c0:]] == [0, 0]        # the order was accepted, but 0.5 is under the floor of 0.6
    assert pol.rule.avoid == {} and [r["confidence"] for r in pol.readings] == [0.5, 0.5]
    alone = run_one(T["T12"], ALL_RULES["plan_rule7"]())[1]
    assert al.moves(res) == al.moves(alone)                          # nothing in force: the lot is the planner's own


def test_a_silent_host_leaves_the_lot_to_the_planner(desk):
    late = []
    desk.host.on_note = lambda lot, i, t, text, state: late.append(i)
    desk.tool.TIMEOUT_S = 0.3
    row, res, pol = desk.run(T["T12"])
    assert row["status"] == "complete" and pol.unanswered == 2 and late == [0, 1] and pol.rule.avoid == {}
    assert al.moves(res) == al.moves(run_one(T["T12"], ALL_RULES["plan_rule7"]())[1])
    assert desk.host.note_command("NOTE_CLOSE", [("NOTEID", 1), ("CONFIDENCE", "0.9"), ("ANSWER_S", "0.0"), ("UNDERSTOOD", b""), ("REPLY", b"")]) \
        == (al.NO_OBJECT, [])                                        # too late: the note is no longer open


def test_the_recorded_answer_fits_only_the_note_and_state_that_were_sent(desk):
    seen = []
    inner = desk.desk.reader

    def reader(*a):
        seen.append(a)
        return inner(*a)
    desk.desk.reader = reader
    c0 = len(desk.desk.closed)
    desk.run(T["T12"])
    assert desk.settle(c0 + 2)
    lot, i, t, text, state = seen[0]
    fresh = lambda: al.RecordedReader(CACHE)  # noqa: E731
    assert fresh()(lot, i, t, text, state)["orders"] == [ORDER]
    for changed in ((lot, i, t, text + " ", state), (lot, i, t, text, state.replace("PM1", "PM4", 1)), (lot, i, t + 1.0, text, state),
                    ("T13", i, t, text, state)):
        with pytest.raises(KeyError):
            fresh()(*changed)


def test_without_remote_control_the_tool_sends_no_note_and_takes_no_order(desk):
    desk.host.go_offline()
    t0 = time.time()
    while desk.eq.listening() and time.time() - t0 < 10:
        time.sleep(0.05)
    try:
        assert not desk.eq.listening()
        assert desk.host.note_command("NOTE_CLOSE", [("NOTEID", 0), ("CONFIDENCE", "0.9"), ("ANSWER_S", "0.0"), ("UNDERSTOOD", b""), ("REPLY", b"")]) \
            == (al.CANT_NOW, [])
        n0 = len(desk.desk.notes)
        row, res, pol = desk.run(T["T12"])
        assert row["status"] == "complete" and pol.unanswered == 2 and len(desk.desk.notes) == n0
    finally:
        desk.host.go_online()
        t0 = time.time()
        while not desk.eq.listening() and time.time() - t0 < 10:
            time.sleep(0.05)
    assert desk.eq.listening()


def test_the_written_result_is_what_the_link_gives(link):
    rows = list(csv.DictReader((al.OUT / "link.csv").open(encoding="utf-8")))
    by = lambda letter, k: sum(int(r[k]) for r in rows if r["set"] == letter)  # noqa: E731
    assert [sum(r["set"] == x for r in rows) for x in "TKWE"] == [40, 40, 16, 12]
    assert [by(x, "same_moves") for x in "TKWE"] == [40, 39, 16, 0] and [by(x, "ok_link") for x in "TKWE"] == [40, 40, 16, 0]
    assert [by(x, "ok_counted") for x in "TKWE"] == [40, 40, 16, 12]
    assert sum(int(r["refused"]) + int(r["unanswered"]) for r in rows) == 0 and by("E", "orders_sent") == 0
    assert [r["lot"] for r in rows if r["set"] == "K" and r["same_moves"] == "0"] == ["K40"]
    again = al.lot_over_link(link, T["T31"], CACHE)
    assert {k: str(v) for k, v in again.items()} == {k: v for k, v in next(r for r in rows if r["lot"] == "T31").items() if k != "set"}
    md = " ".join((al.OUT / "link.md").read_text(encoding="utf-8").split())
    for quote in ("| T1 to T40, notes in four languages | 40 | 49 | 49 | 49 | 0 | 49 | 40 of 40 | 40 of 40 | 40 of 40 |",
                  "All sets: 108 lots, 129 notes, 111 orders, 996 SECS messages of the link",
                  "- all 12 lots of E1 to E12: 0 of 12 pass over the link, 12 of 12 passed in the counted run.",
                  "- K40: 1 of 1 pass over the link, 1 of 1 passed in the counted run."):
        assert quote in md, quote
    plan = " ".join((al.ROOT / "docs" / "v7-test-plan.md").read_text(encoding="utf-8").split())
    for x, lots, name in (("T", 40, "T1 to T40"), ("K", 40, "K1 to K40"), ("W", 16, "W1 to W16"), ("E", 12, "E1 to E12")):
        line = f"| {name} | {lots} | {by(x, 'notes')} | {by(x, 'orders_sent')} | {by(x, 'accepted')} | {by(x, 'same_moves')} of {lots} | {by(x, 'ok_link')} of {lots} |"
        assert line in plan, line

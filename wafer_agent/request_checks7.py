"""Checks for the 12 requests in requests7.json (standard library only).

check(run, t_note) -> list of short text lines, one per broken point.
An empty list means that the request was kept.
"""

ON_THE_WAY = 15.0   # a process that starts within this time after a note is not judged
LIFT = 4.0          # a wafer leaves its chamber about this long after the unload begins
LOTS = {"LL-A": range(0, 6), "LL-B": range(6, 12)}

E4_SECOND_NOTE = 190.0
E5_SECOND_NOTE = 110.0


# ---------------------------------------------------------------- helpers

def _processes(run):
    """(pm, wafer, start, end), sorted by start."""
    return sorted(((p[0], p[1], p[2], p[3]) for p in run.processes), key=lambda p: p[2])


def _by_time(rows):
    return sorted((tuple(r) for r in rows), key=lambda r: r[0])


def _unloads(run):
    """(t_decided, t_begin, pm, wafer, end of process); t_begin is when the
    wafer can really be lifted: the robot may stand at the chamber and wait."""
    ends = {}
    for pm, wafer, _start, end in _processes(run):
        ends[(pm, wafer)] = end
    out = []
    for t, pm, wafer in _by_time(run.unloads):
        end = ends.get((pm, wafer))
        if end is not None:
            out.append((t, max(t, end), pm, wafer, end))
    return out


def _return_times(run):
    """wafer -> time at which its return was decided."""
    return {wafer: t for t, _ll, wafer in _by_time(run.returns)}


# ---------------------------------------------------------------- checks

def check_e1(run, t_note):
    """Nothing else leaves a load lock until wafer 0 is back."""
    back = _return_times(run).get(0)
    if back is None:
        return ["wafer 0 never came back to LL-A"]
    return [
        f"wafer {wafer} left {ll} at {t:.0f} s, before wafer 0 was back ({back:.0f} s)"
        for t, ll, wafer in _by_time(run.new_wafers)
        if wafer != 0 and t_note <= t < back
    ]


def check_e2(run, t_note):
    """Wafers 6, 7, 8 back in LL-B by 150 s."""
    limit = 150.0
    back = _return_times(run)
    broken = []
    for wafer in (6, 7, 8):
        t = back.get(wafer)
        if t is None:
            broken.append(f"wafer {wafer} never came back to LL-B")
        elif t > limit:      # decided at the limit = back a few seconds later: tolerated
            broken.append(f"wafer {wafer} went back only at {t:.0f} s, limit {limit:.0f} s")
    return broken


def check_e3(run, t_note):
    """Returns in number order within each load lock."""
    back = _return_times(run)
    taken_out = {wafer: t for t, _pm, wafer in _by_time(run.unloads)}
    broken = []
    for ll, wafers in LOTS.items():
        for wafer in wafers:
            t = back.get(wafer)
            if t is None or t < t_note or taken_out.get(wafer, t) < t_note:
                continue     # back, or already on the blade, before the note
            late = [w for w in wafers if w < wafer and back.get(w, float("inf")) > t]
            if late:
                names = ", ".join(str(w) for w in late)
                broken.append(f"wafer {wafer} went back to {ll} at {t:.0f} s before wafer {names}")
    return broken


def check_e4(run, t_note):
    """At least 15 s, after the second note 35 s, in the chamber after the end."""
    tolerance = 2.0
    broken = []
    for t, begin, pm, wafer, end in _unloads(run):
        if t < t_note:
            continue
        need = 35.0 if t >= E4_SECOND_NOTE else 15.0
        stayed = begin + LIFT - end
        if stayed < need - tolerance:
            broken.append(f"wafer {wafer} left {pm} {stayed:.0f} s after its process ended "
                          f"(at {begin + LIFT:.0f} s), needed {need:.0f} s")
    return broken


def check_e5(run, t_note):
    """Robot still from 220 to 270 s, and at work from 150 to 200 s."""
    first, last, edge = 220.0, 270.0, 3.0
    lo, hi = first + edge, last - edge
    broken = []
    for t, ll, wafer in _by_time(run.new_wafers):
        if lo < t < hi:
            broken.append(f"new wafer {wafer} taken from {ll} at {t:.0f} s, in the quiet time")
    for _t, begin, pm, wafer, _end in _unloads(run):
        if lo < begin < hi:
            broken.append(f"wafer {wafer} taken out of {pm} at {begin:.0f} s, in the quiet time")
    for t, ll, wafer in _by_time(run.returns):
        if lo < t < hi:
            broken.append(f"wafer {wafer} put back into {ll} at {t:.0f} s, in the quiet time")
    for pm, wafer, start, _end in _processes(run):
        # a place begun before 220 s is over by about 230 s
        if first + 12.0 < start < last:
            broken.append(f"wafer {wafer} put into {pm} at about {start:.0f} s, in the quiet time")

    moves = [r[0] for r in run.new_wafers] + [r[0] for r in run.returns]
    moves += [u[1] for u in _unloads(run)] + [p[2] - LIFT for p in _processes(run)]
    if run.end > 200.0 and not any(150.0 <= t <= 200.0 for t in moves):
        broken.append("the robot stood still from 150 to 200 s although that window was cancelled")
    return broken


def check_e6(run, t_note):
    """5 wafers in PM1, 4 in PM2, 3 in PM3."""
    broken = []
    for pm, want in (("PM1", 5), ("PM2", 4), ("PM3", 3)):
        have = sum(1 for p in _processes(run) if p[0] == pm)
        if have != want:
            broken.append(f"{pm} processed {have} wafers instead of {want}")
    return broken


def check_e7(run, t_note):
    """No chamber runs wafers of both load locks."""
    seen = {}
    broken = []
    for pm, wafer, start, _end in _processes(run):
        ll = run.lot(wafer)
        others = seen.setdefault(pm, set()) - {ll}
        if others and start > t_note + ON_THE_WAY:
            broken.append(f"{pm} ran wafer {wafer} from {ll} at {start:.0f} s "
                          f"after a wafer from {sorted(others)[0]}")
        seen[pm].add(ll)
    return broken


def check_e8(run, t_note):
    """At least 35 s between two process starts."""
    need, tolerance = 35.0, 3.0
    broken = []
    processes = _processes(run)
    for before, this in zip(processes, processes[1:]):
        gap = this[2] - before[2]
        if this[2] > t_note + ON_THE_WAY and gap < need - tolerance:
            broken.append(f"{this[0]} started wafer {this[1]} at {this[2]:.0f} s, only {gap:.0f} s "
                          f"after the start in {before[0]}")
    return broken


def check_e9(run, t_note):
    """PM2 is not loaded or unloaded in the first 20 s of a PM1 process."""
    window, tolerance = 20.0, 3.0
    pm1_starts = [(p[2], p[1]) for p in _processes(run) if p[0] == "PM1"]
    touched = []
    for pm, wafer, start, _end in _processes(run):
        if pm == "PM2" and start > t_note + ON_THE_WAY:
            touched.append((start, f"wafer {wafer} put into PM2"))
    for t, begin, pm, wafer, _end in _unloads(run):
        if pm == "PM2" and t >= t_note:
            touched.append((begin + LIFT, f"wafer {wafer} taken out of PM2"))
    broken = []
    for t, what in sorted(touched):
        for start, wafer in pm1_starts:
            if start < t < start + window - tolerance:
                broken.append(f"{what} at {t:.0f} s, {t - start:.0f} s after PM1 started wafer {wafer}")
    return broken


def check_e10(run, t_note):
    """Wafers 3 and 9 directly after each other in one chamber."""
    place = {}
    count = {}
    for pm, wafer, _start, _end in _processes(run):
        place[wafer] = (pm, count.get(pm, 0))
        count[pm] = count.get(pm, 0) + 1
    if 3 not in place or 9 not in place:
        return ["wafer 3 or wafer 9 was not processed"]
    (pm_3, n_3), (pm_9, n_9) = place[3], place[9]
    if pm_3 != pm_9:
        return [f"wafer 3 ran in {pm_3} but wafer 9 in {pm_9}"]
    between = abs(n_3 - n_9) - 1
    if between > 0:
        return [f"{between} other wafer(s) ran in {pm_3} between wafers 3 and 9"]
    return []


def check_e11(run, t_note):
    """At least 20 s between a return and the next new wafer."""
    need, tolerance = 20.0, 3.0
    returns = _by_time(run.returns)
    broken = []
    for t, ll, wafer in _by_time(run.new_wafers):
        earlier = [r for r in returns if r[0] < t]
        if t < t_note or not earlier:
            continue
        r_t, _r_ll, r_wafer = earlier[-1]
        # both moves reach the load lock about LIFT after they are decided
        gap = t - r_t
        if gap < need - tolerance:
            broken.append(f"new wafer {wafer} taken from {ll} at {t:.0f} s, only about {gap:.0f} s "
                          f"after wafer {r_wafer} went back")
    return broken


def check_e12(run, t_note):
    """Unload begins at most 10 s after the end of the process."""
    limit, tolerance = 10.0, 3.0
    broken = []
    for t, begin, pm, wafer, end in _unloads(run):
        waited = begin - max(end, t_note)
        if t >= t_note and waited > limit + tolerance:
            broken.append(f"wafer {wafer} waited {waited:.0f} s in {pm} after its process "
                          f"ended at {end:.0f} s")
    return broken


CHECKS = {
    "E1": check_e1,
    "E2": check_e2,
    "E3": check_e3,
    "E4": check_e4,
    "E5": check_e5,
    "E6": check_e6,
    "E7": check_e7,
    "E8": check_e8,
    "E9": check_e9,
    "E10": check_e10,
    "E11": check_e11,
    "E12": check_e12,
}

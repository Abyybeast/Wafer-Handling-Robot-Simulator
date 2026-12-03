#!/usr/bin/python3
"""Route the WRH-E01 signals with Freerouting on top of the power copper from route.py.

1. route.py with ROUTE_ONLY=power routes the planes (vias to In1 GND and the In4 +24 V plane), the 0.8 mm motor and
   bridge nets and the 0.5 mm supplies, and locks that copper (wrh-e01-pw.kicad_pcb).
2. This script exports the board to Specctra DSN (KiCad), sets the net classes in the DSN:
     signals 0.20 mm, vias 0.45 / 0.20; +3V3 0.30 mm and +5V 0.40 mm, vias 0.60 / 0.30;
     motor and bridge nets 0.80 mm on F.Cu and B.Cu only; other supplies 0.50 mm; clearance 0.20 mm everywhere,
   runs Freerouting (FREEROUTING_JAR), reads the session file it writes and adds its wires and vias to the board.
   Freerouting 1.9.0 needs a display: it runs under xvfb-run. Freerouting 2.1.0 (headless) left most connections open
   on this board, even on the board without any copper ("maze search algorithm could not be created"), and ignores
   the pass limit, so 1.9.0 is the version used.
3. Ground pour on F.Cu and B.Cu, zone fill, save as wrh-e01<tag>.kicad_pcb; drc.py checks the result.

Run:  ROUTE_ONLY=power ROUTE_TAG=-pw /usr/bin/python3 cad/electronics/route.py
      FREEROUTING_JAR=/path/freerouting-1.9.0.jar /usr/bin/python3 cad/electronics/freeroute.py
      ROUTE_TAG=-fr3 /usr/bin/python3 cad/electronics/freeroute.py --report     (open connections of a routed board)
Freerouting: https://github.com/freerouting/freerouting (GPL-3.0), release v1.9.0, run with Java 21.
"""
from __future__ import annotations

import json
import os
import shutil
import re
import subprocess
import sys
import time

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_pcb  # noqa: E402
import route  # noqa: E402

MM = pcbnew.FromMM
JAR = os.environ.get("FREEROUTING_JAR", "")
SRC = os.environ.get("FR_SRC", "-pw")
TAG = os.environ.get("ROUTE_TAG", "-fr")
PASSES = int(os.environ.get("FR_PASSES", "30"))
TIMEOUT = int(os.environ.get("FR_TIMEOUT_S", "5400"))
WORK = os.environ.get("FR_WORK", os.path.join(gen_pcb.OUT, "freerouting"))
IN4_POWER = os.environ.get("FR_IN4", "power") == "power"
_PW = os.path.join(gen_pcb.OUT, f"route_report{SRC}.json")
# bootstrap nets route.py could not finish go to Freerouting at 0.2 mm, from the vias route.py placed for them
REDO = {f.split(":")[0] for f in (json.load(open(_PW)).get("failed", []) if os.path.exists(_PW) else [])
        if route.early(f.split(":")[0])}

LAYERS = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu, "In3.Cu": pcbnew.In3_Cu,
          "In4.Cu": pcbnew.In4_Cu, "B.Cu": pcbnew.B_Cu}
VIA_S = "Via[0-5]_450:200_um"
VIA_P = "Via[0-5]_600:300_um"


def tokens(text):
    """S-expression tokens of a DSN/SES file (quoted strings kept whole)."""
    return re.findall(r'"[^"]*"|\(|\)|[^\s()]+', text)


def parse(text):
    stack, cur = [], []
    for t in tokens(text):
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        else:
            cur.append(t.strip('"'))
    return cur[0]


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def classes(nets):
    """DSN class blocks: (name, nets, width um, via padstack, layers or None)."""
    power = sorted(n for n in nets if n in route.POWER)
    mid = sorted(n for n in nets if n in route.MID and n not in route.LATE)
    out = [("power", power, 800, VIA_P, ("F.Cu", "B.Cu")), ("mid", mid, 500, VIA_P, None)]
    for n, w in route.LATE.items():
        if n in nets:
            out.append((f"late_{len(out)}", [n], int(w * 1000), VIA_P, None))
    planes = sorted(n for n in nets if n in route.PLANES and n not in route.POWER)   # +24V is in POWER
    out.append(("plane", planes, 300, VIA_P, None))
    taken = {n for c in out for n in c[1]}
    out.insert(0, ("kicad_default", sorted(n for n in nets if n not in taken), 200, VIA_S, None))
    return out


def done_by_route_py(n):
    """Nets route.py has finished in power mode: the planes, the motor and bridge nets, the 0.5 mm supplies, the
    bootstrap nets."""
    return n in route.PLANES or n in route.POWER or (n in route.MID and n not in route.LATE) or (route.early(n) and n not in REDO)


def edit_dsn(text, nets):
    """Signal via padstack, the via list, the planes and the net classes.

    The nets route.py has finished leave the netlist Freerouting sees; their locked copper stays as obstacles without a
    net. (Freerouting 2.1.0 took several of them for open and kept trying to route them at 0.8 mm.) Freerouting also
    reads a plane on a signal layer as solid copper, so no via could pass the +24 V area of In4 (driver band,
    regulator column, connector band); KiCad fills the zone around vias, so that plane becomes a wire keep-out on In4."""
    m = re.search(r"    \(plane \+24V \(polygon In4\.Cu 0 (.*?)\)\)\n", text, re.S)
    if IN4_POWER:
        # Freerouting 1.9.0 also kept vias out of a wire keep-out, so the logic pins of the bridges, which sit inside
        # the +24 V area, could only leave on F.Cu. In4 as a power layer: no tracks on it, vias anywhere.
        text = text.replace(m.group(0), "", 1)
        text = re.sub(r"(\(layer In4\.Cu\n      \(type )signal\)", r"\1power)", text, count=1)
    else:
        text = text.replace(m.group(0), f'    (wire_keepout plane24 (polygon In4.Cu 0 {m.group(1)}))\n', 1)
    text = re.sub(r"    \(plane GND \(polygon In1\.Cu [^)]*\)\)\n", "", text, count=1)
    drop = {n for n in nets if done_by_route_py(n)}
    for n in drop:
        q = re.escape(n)
        text = re.sub(r'    \(net "?%s"?\n      \(pins [^)]*\)\n    \)\n' % q, "", text, count=1)
        text = re.sub(r'\(net "?%s"?\)' % q, "", text)
    nets = set(nets) - drop
    pad_p = re.search(r'\(padstack "Via\[0-5\]_600:300_um"\n(.*?)\n    \)\n', text, re.S)
    pad_s = "    " + pad_p.group(0).replace("600:300", "450:200").replace("600)", "450)")
    text = text.replace(pad_p.group(0), pad_p.group(0) + pad_s, 1)
    text = text.replace(f'(via "{VIA_P}")', f'(via "{VIA_S}" "{VIA_P}")', 1)
    text = re.sub(r"\(rule\n      \(width 250\)", "(rule\n      (width 200)", text, count=1)
    i0 = text.index("    (class kicad_default")
    i1 = text.index("  (wiring")
    blocks = []
    for name, members, w, via, layers in classes(nets):
        if not members:
            continue
        q = " ".join(f'"{n}"' if re.search(r"[^A-Za-z0-9_]", n) else n for n in members)
        lay = f"\n        (use_layer {' '.join(layers)})" if layers else ""
        blocks.append(f'    (class {name} {q}\n      (circuit\n        (use_via "{via}"){lay}\n      )\n'
                      f'      (rule\n        (width {w})\n        (clearance 200.1)\n      )\n    )\n')
    return text[:i0] + "".join(blocks) + "  )\n" + text[i1:]


def add_session(board, ses, nets_by_name):
    """Add the wires and vias of a Specctra session file that are not already on the board."""
    tree = parse(open(ses).read())
    routes = find(tree, "routes")[0]
    res = find(routes, "resolution")[0]
    per_um = float(res[2])
    scale = 1.0 / per_um / 1000.0                       # session units -> mm
    have_t = {(t.GetLayer(), t.GetNetCode(), tuple(sorted([(round(t.GetStart().x / 1e3), round(t.GetStart().y / 1e3)),
                                                          (round(t.GetEnd().x / 1e3), round(t.GetEnd().y / 1e3))])))
              for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T}
    have_v = {(v.GetNetCode(), round(v.GetPosition().x / 1e3), round(v.GetPosition().y / 1e3))
              for v in board.GetTracks() if v.Type() == pcbnew.PCB_VIA_T}
    nt = nv = 0
    for net in find(find(routes, "network_out")[0], "net"):
        name = net[1]
        if name not in nets_by_name or done_by_route_py(name):     # route.py copper is on the board already
            continue
        ni = nets_by_name[name]
        for w in find(net, "wire"):
            path = find(w, "path")[0]
            lay, width = LAYERS[path[1]], float(path[2]) * scale
            pts = [(float(path[k]) * scale, -float(path[k + 1]) * scale) for k in range(3, len(path) - 1, 2)]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                a, b = (round(x0 * 1e3), round(y0 * 1e3)), (round(x1 * 1e3), round(y1 * 1e3))
                if a == b or (lay, ni.GetNetCode(), tuple(sorted([a, b]))) in have_t:
                    continue
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
                t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
                t.SetWidth(MM(width))
                t.SetLayer(lay)
                t.SetNet(ni)
                board.Add(t)
                nt += 1
        for v in find(net, "via"):
            x, y = float(v[2]) * scale, -float(v[3]) * scale
            if (ni.GetNetCode(), round(x * 1e3), round(y * 1e3)) in have_v:
                continue
            d, drill = (0.45, 0.2) if "450:200" in v[1] else (0.6, 0.3)
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            via.SetWidth(MM(d))
            via.SetDrill(MM(drill))
            via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            via.SetNet(ni)
            board.Add(via)
            nv += 1
    return nt, nv


def track_key(t):
    p = t.GetPosition() if t.Type() == pcbnew.PCB_VIA_T else None
    if p is not None:
        return ("v", t.GetNetname(), round(p.x / 1e3), round(p.y / 1e3))
    a, b = sorted([(round(t.GetStart().x / 1e3), round(t.GetStart().y / 1e3)), (round(t.GetEnd().x / 1e3), round(t.GetEnd().y / 1e3))])
    return ("t", t.GetLayer(), t.GetNetname(), a, b)


def ground_pour(board, gnd):
    for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(lay)
        z.SetNet(gnd)
        z.SetLocalClearance(MM(0.3))
        z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for (x, y) in ((0.5, 0.5), (gen_pcb.W - 0.5, 0.5), (gen_pcb.W - 0.5, gen_pcb.H - 0.5), (0.5, gen_pcb.H - 0.5)):
            ol.Append(MM(x), MM(y))
        board.Add(z)


def settings(folder):
    """Freerouting reads <java.io.tmpdir>/freerouting/freerouting.json; the -mp option alone did not stop it."""
    os.makedirs(folder, exist_ok=True)
    cfg = {"profile": {"email": "", "allow_telemetry": False, "allow_contact": False},
           "gui": {"enabled": False},
           "router": {"job_timeout": "12:00:00", "max_passes": PASSES, "max_threads": 1,
                      "optimizer": {"max_passes": int(os.environ.get("FR_OPT_PASSES", "0")), "max_threads": 1}},
           "usage_and_diagnostic_data": {"disable_analytics": True},
           "feature_flags": {"multi_threading": False}}
    json.dump(cfg, open(os.path.join(folder, "freerouting.json"), "w"), indent=1)


def main():
    if not JAR or not os.path.isfile(JAR):
        sys.exit("set FREEROUTING_JAR to the Freerouting jar (freerouting-1.9.0.jar)")
    os.makedirs(WORK, exist_ok=True)
    src = os.path.join(gen_pcb.OUT, f"wrh-e01{SRC}.kicad_pcb")
    board = pcbnew.LoadBoard(src)
    nets = {n.GetNetname(): n for n in board.GetNetsByName().values() if n.GetNetname()}
    lock_from = os.environ.get("FR_LOCK_FROM")
    if lock_from:                                   # a routed board again: the route.py copper of that board stays fixed
        ref = pcbnew.LoadBoard(os.path.join(gen_pcb.OUT, f"wrh-e01{lock_from}.kicad_pcb"))
        keys = {track_key(t) for t in ref.GetTracks()}
        for t in board.GetTracks():
            t.SetLocked(track_key(t) in keys)
    nc = board.GetDesignSettings().m_NetSettings.m_DefaultNetClass
    nc.SetTrackWidth(MM(0.2))
    nc.SetViaDiameter(MM(0.45))
    nc.SetViaDrill(MM(0.2))
    dsn = os.path.join(WORK, f"wrh-e01{TAG}.dsn")
    ses = os.path.join(WORK, f"wrh-e01{TAG}.ses")
    if not pcbnew.ExportSpecctraDSN(board, dsn):
        sys.exit("DSN export failed")
    if not os.environ.get("FR_RAW"):
        text = edit_dsn(open(dsn).read(), set(nets))
        open(dsn, "w").write(text)
    reuse = os.environ.get("FR_REUSE_SES") == "1" and os.path.exists(ses)   # import a finished session again
    if os.path.exists(ses) and not reuse:
        os.remove(ses)
    t0 = time.time()
    legacy = os.path.basename(JAR).startswith("freerouting-1.")
    if legacy:                                              # 1.x has no headless mode
        xvfb = ["xvfb-run", "-a"] if shutil.which("xvfb-run") else []   # Linux without a display; on Windows the window opens
        cmd = xvfb + ["java", "-Xmx3g", f"-Djava.io.tmpdir={WORK}", "-jar", os.path.abspath(JAR),
               "-de", dsn, "-do", ses, "-mp", str(PASSES),
               "-oit", os.environ.get("FR_OIT", "0.005")]          # optimizer stops below 0.5 % gain per pass
    else:
        settings(os.path.join(WORK, "freerouting"))
        cmd = ["java", "-Xmx4g", f"-Djava.io.tmpdir={WORK}", "-jar", os.path.abspath(JAR), "-de", dsn, "-do", ses,
               "-mp", str(PASSES), "--gui.enabled=false"]
    log = open(os.path.join(WORK, f"freerouting{TAG}{'-import' if reuse else ''}.log"), "w")
    try:
        if not reuse:
            subprocess.run(cmd, cwd=WORK, stdout=log, stderr=subprocess.STDOUT, timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        print("Freerouting timed out", flush=True)
    elapsed = time.time() - t0
    if reuse:                                               # time of the run that wrote the session, from its log
        txt = open(os.path.join(WORK, f"freerouting{TAG}.log")).read()
        elapsed = sum(60 * float(m or 0) + float(sec) for m, sec in
                      re.findall(r"was completed in (?:(\d+) minute\(s\) )?([\d.]+) seconds", txt))
    if not os.path.exists(ses):
        sys.exit("Freerouting wrote no session file; see " + log.name)
    # the session holds every wire Freerouting may move (all but the fixed ones): the earlier free copper of the nets it
    # routed goes, the session's goes in. route.py's copper is locked and stays.
    # the removed items stay referenced until the board is saved: a PCB_VIA freed from Python crashes pcbnew
    gone = [t for t in board.GetTracks() if not t.IsLocked() and not done_by_route_py(t.GetNetname())]
    for t in gone:
        board.Remove(t)
    nt, nv = add_session(board, ses, nets)
    if not any(z.GetNetname() == "GND" and z.GetLayer() == pcbnew.F_Cu for z in board.Zones()):
        ground_pour(board, nets["GND"])
    for fp in board.GetFootprints():
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    out = os.path.join(gen_pcb.OUT, f"wrh-e01{TAG}.kicad_pcb")
    board.Save(out)
    report({"freerouting_s": round(elapsed, 1), "passes_max": PASSES, "tracks_added": nt, "vias_added": nv})


def report(extra=None):
    """route_report<tag>.json: track and via counts and the connections KiCad still finds open ("failed")."""
    out = os.path.join(gen_pcb.OUT, f"wrh-e01{TAG}.kicad_pcb")
    board = pcbnew.LoadBoard(out)
    os.makedirs(WORK, exist_ok=True)
    rpt = os.path.join(WORK, f"drc{TAG}.rpt")
    pcbnew.WriteDRCReport(board, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
    failed = []
    for block in open(rpt).read().split("\n["):
        if not block.startswith("unconnected_items]"):
            continue
        ends = re.findall(r"@\([^)]*\): (.*)", block)
        net = re.search(r"\[([^\]]+)\]", ends[0]).group(1) if ends else "?"
        names = []
        for e in ends:
            m = re.match(r"Pad (\S+) \[[^\]]*\] of (\S+)", e)
            names.append(f"{m.group(2)}.{m.group(1)}" if m else e.split(" [")[0].split(",")[0])
        failed.append(f"{net}: " + " - ".join(names))
    rep = {"router": "route.py (power nets) + Freerouting 1.9.0 (signals)",
           "tracks": sum(1 for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T),
           "vias": sum(1 for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T),
           "failed": failed}
    rep.update(extra or {})
    path = os.path.join(gen_pcb.OUT, f"route_report{TAG}.json")
    if extra is None and os.path.exists(path):          # report only: keep the timing of the routing run
        old = json.load(open(path))
        rep = {**{k: v for k, v in old.items() if k not in rep}, **rep}
    json.dump(rep, open(path, "w"), indent=1)
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in rep.items()}))


if __name__ == "__main__":
    report() if "--report" in sys.argv else main()

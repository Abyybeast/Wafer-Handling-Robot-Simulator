#!/usr/bin/python3
"""Close the connections Freerouting left open on the WRH-E01 board with route.py's search.

The routed board (wrh-e01<ROUTE_TAG>.kicad_pcb from freeroute.py) is loaded with all its copper fixed. For every net
that is not a plane, the copper of the net is split into connected groups (per layer, joined through vias and plated
holes); each group that holds a pad and is not joined to the largest one is connected to it by an A* path on the
0.1 mm grid (same clearance rules as route.py, no escape rings, no rip-up of other nets); the sense resistor of a
current shunt is joined to the shunt pad itself (Kelvin connection). Writes
wrh-e01<FIN_TAG>.kicad_pcb; freeroute.py --report with ROUTE_TAG=<FIN_TAG> lists what is still open.

Run:  ROUTE_TAG=-fr3 FIN_TAG=-fr3f /usr/bin/python3 cad/electronics/finish_route.py
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import sys
import time

os.environ["ROUTE_RING"] = "0"
os.environ.pop("ROUTE_ONLY", None)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import pcbnew  # noqa: E402
from scipy import ndimage  # noqa: E402

import gen_pcb  # noqa: E402
import route  # noqa: E402

TAG = os.environ.get("ROUTE_TAG", "-fr3")
ONLY_POWER = os.environ.get("FIN_ONLY", "") == "power"      # repair the power copper of a route.py board before Freerouting
FIN = os.environ.get("FIN_TAG", TAG + "f")
MM = pcbnew.FromMM


class Finisher(route.Router):
    do_stubs = False

    def load(self):
        """Tracks and vias already on the board become fixed copper of their nets."""
        lay = {v: k for k, v in enumerate(route.LAYER)}
        for t in self.b.GetTracks():
            net = t.GetNetname()
            if net not in self.nid:
                continue
            k = self.nid[net]
            if t.Type() == pcbnew.PCB_VIA_T:
                x, y = route.mm(t.GetPosition().x), route.mm(t.GetPosition().y)
                i, j = self.G.ij(x, y)
                self.holes[i, j] = True
                for L in range(route.NL):
                    self.G.paint_seg(self.G.fixed, L, k, x, y, x, y, route.mm(t.GetWidth()))
            elif t.GetLayer() in lay:
                x0, y0, x1, y1 = (route.mm(v) for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y))
                self.G.paint_seg(self.G.fixed, lay[t.GetLayer()], k, x0, y0, x1, y1, route.mm(t.GetWidth()))

    def groups(self, net):
        """Connected groups of the copper of a net: lists of (L, i, j) cells, and which of them hold a pad."""
        k = self.nid[net]
        cf, cw = self.G.core[id(self.G.fixed)], self.G.core[id(self.G.wire)]
        labs = []
        for L in range(route.NL):
            lab, _ = ndimage.label((cf[L] == k) | (cw[L] == k), structure=np.ones((3, 3)))
            labs.append(lab)
        parent = {}

        def find(a):
            while parent.setdefault(a, a) != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        for i, j in zip(*np.nonzero(self.holes)):
            ids = [(L, int(labs[L][i, j])) for L in range(route.NL) if labs[L][i, j] > 0]
            for a in ids[1:]:
                parent[find(a)] = find(ids[0])
        cells = {}
        for L in range(route.NL):
            ii, jj = np.nonzero(labs[L])
            for i, j in zip(ii, jj):
                cells.setdefault(find((L, int(labs[L][i, j]))), set()).add((L, int(i), int(j)))
        padded = set()
        for fp, pad in self.pads.get(net, []):
            for c in self.pad_cells(fp, pad):
                L, i, j = c
                if labs[L][i, j] > 0:
                    padded.add(find((L, int(labs[L][i, j]))))
        return [cells[g] for g in cells if g in padded]

    def finish(self):
        t0 = time.time()
        done, left = [], []
        for net in sorted(self.pads):
            if net in route.PLANES or len(self.pads[net]) < 2:
                continue
            if ONLY_POWER and not (net in route.POWER or route.early(net)):
                continue
            gs = sorted(self.groups(net), key=len, reverse=True)
            if len(gs) < 2:
                continue
            w = route.width_of(net)
            sense, shunt = self.kelvin(net)
            sense_cells = {c for fp, p in sense for c in self.pad_cells(fp, p)}
            # Kelvin: a group that holds a sense resistor and not the shunt joins the shunt pad itself at 0.2 mm
            kel = [g for g in gs if shunt and (g & sense_cells) and not (g & shunt)]
            pw = [g for g in gs if g not in kel]
            jobs = [(g, None, w) for g in pw[1:]] + [(g, shunt, route.W_SIG) for g in kel]
            tree = set(pw[0]) if pw else set()
            for g, tgt, wj in jobs:
                tgt = tree if tgt is None else tgt
                path = self.connect(net, g, tgt, wj, max_exp=3000000)
                if path is None and wj > route.W_SIG and net not in route.POWER:   # phase current never on 0.2 mm
                    path = self.connect(net, g, tgt, route.W_SIG, max_exp=3000000)
                if path is None:
                    left.append(net)
                    continue
                done.append(net)
                tree |= set(path) | g
            print(f"  {net}: {len(gs) - 1} open, {time.time() - t0:.0f} s", flush=True)
        return done, left

    def write_new(self, out):
        """Only the new tracks and vias go on the board; then the zones are filled again."""
        b = self.b
        layer = dict(enumerate(route.LAYER))
        nt = nv = 0
        for net, wd in self.wires.items():
            for (L, x0, y0, x1, y1, w) in wd["t"]:
                if abs(x0 - x1) < 1e-9 and abs(y0 - y1) < 1e-9:
                    continue
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
                t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
                t.SetWidth(MM(w))
                t.SetLayer(layer[L])
                t.SetNet(self.nets[net])
                b.Add(t)
                nt += 1
            for (x, y) in {(round(x, 3), round(y, 3)) for (x, y) in wd["v"]}:
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                d, dr = route.via_size(net)
                v.SetWidth(MM(d))
                v.SetDrill(MM(dr))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(self.nets[net])
                b.Add(v)
                nv += 1
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(out)
        return nt, nv


def remove_dangling(b, work, rounds=3):
    """Vias joined to copper on one layer only and tracks with a free end (KiCad's via_dangling / track_dangling):
    leftovers of rip-up and of stub vias the search did not leave through. Found with KiCad's DRC, removed, again."""
    import re
    removed, gone = 0, []           # removed items stay referenced: freeing a PCB_VIA from Python breaks pcbnew's typing
    rpt = os.path.join(work, "dangling.rpt")
    tmp = os.path.join(work, "dangling.kicad_pcb")
    for _ in range(rounds):
        b.Save(tmp)                  # DRC in another process: after WriteDRCReport, pcbnew hands Python untyped objects
        subprocess.run([sys.executable, "-c", "import pcbnew, sys; c = pcbnew.LoadBoard(sys.argv[1]); "
                        "pcbnew.ZONE_FILLER(c).Fill(c.Zones()); "
                        "pcbnew.WriteDRCReport(c, sys.argv[2], pcbnew.EDA_UNITS_MILLIMETRES, True)", tmp, rpt],
                       check=True)
        spots = []
        for block in open(rpt).read().split("\n["):
            kind = block.split("]", 1)[0]
            if kind not in ("via_dangling", "track_dangling"):
                continue
            m = re.search(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): (Via|Track) \[([^\]]*)\] on ([^,\s]+)(?:, length ([\d.]+) mm)?",
                          block)
            if m:
                spots.append((float(m.group(1)), float(m.group(2)), m.group(3), m.group(4), m.group(5),
                              float(m.group(6)) if m.group(6) else None))
        if not spots:
            break
        for t in list(b.GetTracks()):
            is_via = t.Type() == pcbnew.PCB_VIA_T
            for (x, y, kind, net, layer, length) in spots:
                if t.GetNetname() != net or (kind == "Via") != is_via:
                    continue
                if not is_via and (t.GetLayerName() != layer or abs(route.mm(t.GetLength()) - length) > 0.0006):
                    continue                               # the dangling track itself, not a neighbour at its end
                pts = [t.GetPosition()] if is_via else [t.GetStart(), t.GetEnd()]
                if any(abs(route.mm(q.x) - x) < 0.002 and abs(route.mm(q.y) - y) < 0.002 for q in pts):
                    b.Remove(t)
                    gone.append(t)
                    removed += 1
                    break
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    return removed


def main():
    src = os.path.join(gen_pcb.OUT, f"wrh-e01{TAG}.kicad_pcb")
    board = pcbnew.LoadBoard(src)
    f = Finisher(board)
    f.load()
    done, left = f.finish()
    out = os.path.join(gen_pcb.OUT, f"wrh-e01{FIN}.kicad_pcb")
    nt, nv = f.write_new(out)
    if not ONLY_POWER:                                     # the final board: no dangling vias or track ends
        board = pcbnew.LoadBoard(out)
        nd = remove_dangling(board, tempfile.gettempdir())
        board.Save(out)
        print(f"removed {nd} dangling vias and tracks", flush=True)
    rep_src = os.path.join(gen_pcb.OUT, f"route_report{TAG}.json")
    rep = json.load(open(rep_src)) if os.path.exists(rep_src) else {}
    rep.update(finished_by_route_py=len(done), finish_tracks=nt, finish_vias=nv)
    json.dump(rep, open(os.path.join(gen_pcb.OUT, f"route_report{FIN}.json"), "w"), indent=1)
    print(json.dumps({"closed": len(done), "still_open_nets": sorted(set(left)), "tracks": nt, "vias": nv}))


if __name__ == "__main__":
    main()

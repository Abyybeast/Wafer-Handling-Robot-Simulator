#!/usr/bin/python3
"""Move the SH1_B current-sense tap of the routed WRH-E01 board onto the shunt pad (Kelvin connection).

On the routed board (wrh-e01-fr13f) the SH1_B sense line leaves through a via at (45.4, 20.6), on the 0.8 mm current
track 0.6 mm before it reaches the R26 pad, so the sense voltage includes the drop of that piece of track (about
0.2 mOhm against the 10 mOhm shunt, 2 % gain error). The other five shunts already tap their pad. This script removes
that via and its two 0.2 mm stubs and taps the pad itself: a via 2 mm from the corner where the current enters, and a
0.2 mm top-layer track back to the existing sense line. The script stops if the copper is not where it expects it.

Run:  FIX_SRC=-fr13f FIX_TAG=-fr13k /usr/bin/python3 cad/electronics/kelvin_fix.py
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402

import gen_pcb  # noqa: E402

SRC = os.environ.get("FIX_SRC", "-fr13f")
TAG = os.environ.get("FIX_TAG", "-fr13k")
MM = pcbnew.FromMM
NET, SHUNT = "SH1_B", "R26"
OLD_VIA = (45.4, 20.6)
OLD_STUBS = {((45.4, 20.6), (45.1, 20.3)), ((45.1, 20.3), (44.8, 20.3))}
NEW_VIA = (44.6, 18.2)                       # in the R26 pad, 0.23 mm from the top-layer track beside it
NEW_TRACK = [(44.6, 18.2), (45.4, 19.0), (45.4, 20.6)]   # top layer, back to the sense line at the old via


def pt(v):
    return (round(v.x / 1e6, 3), round(v.y / 1e6, 3))


def main():
    b = pcbnew.LoadBoard(os.path.join(gen_pcb.OUT, f"wrh-e01{SRC}.kicad_pcb"))
    net = b.GetNetsByName()[NET]
    pad = [p for p in b.FindFootprintByReference(SHUNT).Pads() if p.GetNetname() == NET][0]
    assert pad.HitTest(pcbnew.VECTOR2I(MM(NEW_VIA[0]), MM(NEW_VIA[1]))), "new via not on the shunt pad"
    gone = []
    for t in list(b.GetTracks()):
        if t.GetNetname() != NET:
            continue
        if t.Type() == pcbnew.PCB_VIA_T and pt(t.GetPosition()) == OLD_VIA:
            gone.append(t)
        elif t.Type() == pcbnew.PCB_TRACE_T and t.GetLayer() == pcbnew.B_Cu and t.GetWidth() < MM(0.21):
            if (pt(t.GetStart()), pt(t.GetEnd())) in OLD_STUBS or (pt(t.GetEnd()), pt(t.GetStart())) in OLD_STUBS:
                gone.append(t)
    assert len(gone) == 3, f"expected the via and two stubs, found {len(gone)}"
    for t in gone:                                         # kept referenced: a PCB_VIA freed from Python crashes pcbnew
        b.Remove(t)
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(MM(NEW_VIA[0]), MM(NEW_VIA[1])))
    v.SetWidth(MM(0.6))
    v.SetDrill(MM(0.3))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(net)
    b.Add(v)
    for (x0, y0), (x1, y1) in zip(NEW_TRACK, NEW_TRACK[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
        t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        t.SetWidth(MM(0.2))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(net)
        b.Add(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    out = os.path.join(gen_pcb.OUT, f"wrh-e01{TAG}.kicad_pcb")
    b.Save(out)
    print(f"{NET}: sense tap moved onto {SHUNT}; wrote {os.path.basename(out)}")


if __name__ == "__main__":
    main()

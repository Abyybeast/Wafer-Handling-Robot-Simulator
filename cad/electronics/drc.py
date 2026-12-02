#!/usr/bin/python3
"""KiCad design-rule check of the routed board (pcbnew.WriteDRCReport, KiCad's own DRC engine), summarised to JSON.

Run:  /usr/bin/python3 cad/electronics/drc.py   -> wrh-e01/drc.rpt (KiCad report) and wrh-e01/drc.json
"""
from __future__ import annotations

import json
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "wrh-e01", "wrh-e01.kicad_pcb")


def main(path=PCB):
    b = pcbnew.LoadBoard(path)
    b.GetDesignSettings().m_MinThroughDrill = pcbnew.FromMM(0.2)   # as gen_pcb.py: thermal vias of the DRV8412 footprint
    sys.path.insert(0, HERE)
    import netlist
    lib = {p["ref"]: p["fp"] for p in netlist.build()}
    for fp in b.GetFootprints():                                   # library links (boards routed before gen_pcb set them)
        if not str(fp.GetFPID().GetLibNickname()) and fp.GetReference() in lib:
            ln, name = lib[fp.GetReference()].split(":")
            fp.SetFPID(pcbnew.LIB_ID(ln, name))
    b.Save(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    rpt = os.path.join(os.path.dirname(path), "drc.rpt")
    pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = open(rpt).read()
    n_v = int(re.search(r"\*\* Found (\d+) DRC violations \*\*", txt).group(1))
    n_u = int(re.search(r"\*\* Found (\d+) unconnected pads \*\*", txt).group(1))
    m = re.search(r"\*\* Found (\d+) Footprint errors \*\*", txt)
    n_f = int(m.group(1)) if m else 0
    kinds = {}
    for k in re.findall(r"^\[(\w+)\]:", txt, re.M):
        kinds[k] = kinds.get(k, 0) + 1
    out = {"violations": n_v, "unconnected": n_u, "footprint_errors": n_f, "by_kind": kinds, "report": "drc.rpt"}
    json.dump(out, open(os.path.join(os.path.dirname(path), "drc.json"), "w"), indent=1)
    print(json.dumps(out))
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else PCB)

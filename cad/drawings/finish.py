"""Finish a stamped sheet: GD&T symbols that the ISO 3098 font (osifont) lacks are set in DejaVu Sans
(parallelism U+2225, perpendicularity drawn as U+22A5, the same ISO 1101 symbol).

Run:  python cad/drawings/finish.py WRH-002 ...   (reads src/<id>_mcp.dxf, writes src/<id>_final.dxf)
"""
import sys
from pathlib import Path

import ezdxf

SRC = Path(__file__).resolve().parent / "src"
for sid in sys.argv[1:]:
    fn = SRC / f"{sid}_mcp.dxf" if (SRC / f"{sid}_mcp.dxf").exists() else SRC / f"{sid}_base.dxf"
    doc = ezdxf.readfile(fn)
    if "GDTSYM" not in doc.styles:
        doc.styles.new("GDTSYM", dxfattribs={"font": "DejaVuSans.ttf"})
    n = 0
    for e in doc.modelspace().query("TEXT MTEXT"):
        txt = e.dxf.text if e.dxftype() == "TEXT" else e.text
        if "⟂" in txt or "∥" in txt:
            txt = txt.replace("⟂", "⊥")
            if e.dxftype() == "TEXT":
                e.dxf.text = txt
            else:
                e.text = txt
            e.dxf.style = "GDTSYM"
            n += 1
    doc.saveas(SRC / f"{sid}_final.dxf")
    print(sid, "symbols restyled:", n, "->", f"{sid}_final.dxf")

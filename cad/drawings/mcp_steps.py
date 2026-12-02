"""Print the AutoCAD MCP cad_batch steps that stamp the ISO symbols on a base sheet (run by hand or by an agent).

Datum features (ISO 5459 / ISO 1101), feature control frames (ISO 1101) and surface texture symbols (ISO 21920-1)
come from cad/drawings/src/<id>_mcp.json; the batch opens <id>_base.dxf and saves <id>_mcp.dxf.
"""
import json
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"


def steps(sid):
    m = json.loads((SRC / f"{sid}_mcp.json").read_text())
    S = m["S"]
    out = [{"tool": "drawing_open", "args": {"path": str(SRC / f"{sid}_base.dxf")}}]
    for d in m.get("datums", []):
        out.append({"tool": "datum_feature", "args": {"letter": d["letter"], "x": round(d["x"], 3), "y": round(d["y"], 3), "size": 3.5 / 0.84 * S, "layer": "DIM"}})
    for f in m.get("frames", []):
        a = {"symbol": f["symbol"], "tolerance": f["tolerance"], "x": round(f["x"], 3), "y": round(f["y"], 3), "height": 3.5 / 0.6 * S, "layer": "DIM"}
        if f.get("datums"):
            a["datums"] = f["datums"]
        if f.get("diameter"):
            a["diameter"] = True
        out.append({"tool": "gd_frame", "args": a})
    th = min((2.5, 3.5, 5.0, 7.0, 10.0, 14.0, 20.0), key=lambda v: abs(v - 3.5 * S))   # ISO 1302 text heights only
    for t in m.get("textures", []):
        a = {"x": round(t["x"], 3), "y": round(t["y"], 3), "ra": t["ra"], "machining": t.get("machining", "required"), "height": th}
        if t.get("process"):
            a["process"] = t["process"]
        if t.get("rotation"):
            a["rotation"] = t["rotation"]
        if t.get("leader_to"):
            a["leader_to"] = [round(v, 3) for v in t["leader_to"]]
        out.append({"tool": "surface_texture", "args": a})
    g = m.get("general_texture")
    if g:
        out.append({"tool": "surface_texture", "args": {"x": round(g.get("x", 356.0), 3), "y": round(g.get("y", 22.0), 3), "ra": g["ra"],
                                                        "machining": g["machining"], "height": th}})
    out.append({"tool": "drawing_save", "args": {"path": str(SRC / f"{sid}_mcp.dxf")}})
    out.append({"tool": "document_close", "args": {}})
    return out


if __name__ == "__main__":
    print(json.dumps(steps(sys.argv[1])))


def deliver_steps(sid):
    req = json.loads((SRC.parent / "req" / f"{sid}.json").read_text())
    return [{"tool": "drawing_open", "args": {"path": str(SRC / f"{sid}_final.dxf")}},
            {"tool": "drawing_deliver", "args": {"output_dir": str(SRC.parent / sid), "formats": ["dxf", "pdf", "png"], "min_score": 90,
                                                 "strict_critique": False, "requirements": req}},
            {"tool": "document_close", "args": {"discard": True}}]

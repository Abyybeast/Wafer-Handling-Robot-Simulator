"""Build the one-file simulator page docs/sim.html from web/*.js, web/app.css and the parameter table.
(docs/index.html is the start page since 2026-12-22, built by tools/build_start.py.)

Runs the JS-vs-Python golden check first (tests/golden.py + web/check.mjs) and writes its result into the page.
Usage: python web/build.py [--skip-check]
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUT = ROOT / "docs" / "sim.html"
JS = ["physics.js", "plot.js", "view.js", "cad3d.js", "app.js", "studies.js", "cadtab.js"]


def parity() -> str:
    if "--skip-check" in sys.argv or shutil.which("node") is None:
        return "not run at build"
    sys.path.insert(0, str(ROOT))
    from tests import golden
    golden.OUT.write_text(json.dumps(golden.build(), indent=0))
    r = subprocess.run(["node", str(WEB / "check.mjs")], capture_output=True, text=True)
    m = re.search(r"(\d+)/(\d+) checks passed", r.stdout)
    if r.returncode != 0 or not m:
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit("JS port does not match the Python reference")
    return f"{m.group(1)}/{m.group(2)} golden checks passed at build"


def b64png(path: Path, width: int | None = None) -> str:
    import base64
    import io
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def cad_data():
    """FreeCAD meshes, mass properties, checks, FE results, torques and drawings for the CAD & FE tab."""
    cad = ROOT / "cad"
    if not (cad / "mesh" / "parts.json").exists():
        return None
    sys.path.insert(0, str(cad))
    import design
    res = json.loads((ROOT / "report" / "results.json").read_text())
    drawings = []
    sys.path.insert(0, str(ROOT / "drawings"))
    from sheet_index import SHEETS
    for sid in SHEETS:
        man = ROOT / "drawings" / sid / "manifest.json"
        mj = ROOT / "drawings" / "src" / f"{sid}_mcp.json"
        if not man.exists() or not mj.exists():
            continue
        m = json.loads(man.read_text())
        t = json.loads(mj.read_text())["title"]
        acc = json.loads((ROOT / "drawings" / sid / "acceptance.json").read_text())
        ov = ROOT / "drawings" / sid / "overlap.json"
        sheet = ROOT / "drawings" / sid / f"{sid}_blueprint.png"
        sc = m.get("score", {})
        drawings.append({"id": sid, "title": t["title"].capitalize(), "scale": t["scale"], "required": acc["counts"]["required"],
                         "pass": acc["counts"]["pass"], "score": sc.get("score"), "grade": sc.get("grade"), "errors": sc.get("errors"),
                         "warnings": sc.get("warnings"), "overlaps": len(json.loads(ov.read_text())["findings"]) if ov.exists() else None,
                         "img": b64png(sheet, 1000) if sheet.exists() else None})
    el = ROOT / "pcb" / "wrh-e01"
    elec = {"route": json.loads((el / "route_report.json").read_text()) if (el / "route_report.json").exists() else None,
            "drc": json.loads((el / "drc.json").read_text()) if (el / "drc.json").exists() else None,
            "sch": json.loads((el / "wrh-e01.overlap.json").read_text()) if (el / "wrh-e01.overlap.json").exists() else None,
            "board": json.loads((ROOT / "pcb" / "board.json").read_text()),
            "img": b64png(el / "wrh-e01_blueprint.png", 1400) if (el / "wrh-e01_blueprint.png").exists() else None,
            "pcb": [b64png(el / f"render_{n}.png", 1400) for n in ("top", "bottom", "in2", "in3", "in4") if (el / f"render_{n}.png").exists()]}
    if elec["route"]:
        elec["route"] = {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in elec["route"].items()}
    return {"mesh": json.loads((cad / "mesh" / "parts.json").read_text()),
            "mass": json.loads((cad / "mass_properties.json").read_text()),
            "checks": json.loads((cad / "checks.json").read_text()),
            "fe": json.loads((cad / "fe" / "results.json").read_text()),
            "design": design.table_rows(), "torques": res["torques"], "drawings": drawings, "vib_cad": res.get("vibration", {}).get("cad_fn"),
            "drive": res.get("drive"), "elec": elec,
            "images": {"fe": [b64png(WEB / "fe_blade.png", 1400), b64png(WEB / "fe_arm.png", 1100)]}}


def main():
    par = parity()
    html = (WEB / "index.src.html").read_text(encoding="utf-8")
    css = (WEB / "app.css").read_text(encoding="utf-8")
    table = json.loads((ROOT / "wafer_sim" / "data" / "params.json").read_text(encoding="utf-8"))
    js = "\n".join((WEB / f).read_text(encoding="utf-8") for f in JS)
    cdat = cad_data()
    init = f'\nwindow.PARITY = {json.dumps(par)};\nInteractiveApp.build();\nStudies.build();\n'
    html = html.replace("/*CSS*/", css).replace("/*PARAMS*/", json.dumps(table, separators=(",", ":")) + ";\nwindow.CAD_DATA = " + json.dumps(cdat, separators=(",", ":")))
    html = html.replace("<script>/*JS*/</script>", "<script>\n" + js.replace("</script", "<\\/script") + init + "</script>")
    sys.path.insert(0, str(WEB))
    import sitenav
    html = sitenav.insert(html, "sim")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(html) / 1024:.0f} kB); parity: {par}")


if __name__ == "__main__":
    main()

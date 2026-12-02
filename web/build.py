"""Build the one-file simulator page docs/index.html from web/*.js, web/app.css and the parameter table.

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
OUT = ROOT / "docs" / "index.html"
JS = ["physics.js", "plot.js", "view.js", "app.js", "studies.js"]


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


def main():
    par = parity()
    html = (WEB / "index.src.html").read_text(encoding="utf-8")
    css = (WEB / "app.css").read_text(encoding="utf-8")
    table = json.loads((ROOT / "wafer_sim" / "data" / "params.json").read_text(encoding="utf-8"))
    js = "\n".join((WEB / f).read_text(encoding="utf-8") for f in JS)
    init = f'\nwindow.PARITY = {json.dumps(par)};\nInteractiveApp.build();\nStudies.build();\n'
    html = html.replace("/*CSS*/", css).replace("/*PARAMS*/", json.dumps(table, separators=(",", ":")))
    html = html.replace("<script>/*JS*/</script>", "<script>\n" + js.replace("</script", "<\\/script") + init + "</script>")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(html) / 1024:.0f} kB); parity: {par}")


if __name__ == "__main__":
    main()

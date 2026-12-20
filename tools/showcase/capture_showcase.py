"""Slide captures of docs/showcase.html, taken with headless Chrome through the page's own routes (?route=walkthrough-step-4,
?route=overview-view-pm3, ...; headless Chrome leaves the page top unpainted after a #fragment jump). Writes 1920 x 1080 and 1080 x 1080 PNGs of the overview, every walkthrough step, the equipment
views, the flow diagram and the balances into presentation-assets/showcase/. The square close-ups of single units are
cropped to the 3D view. WebGL runs on SwiftShader, so no GPU is needed. Needs Pillow.

  python tools/showcase/capture_showcase.py            # every shot
  python tools/showcase/capture_showcase.py view_      # only shots whose name starts with this
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "docs" / "showcase.html").as_uri()
OUT = ROOT / "presentation-assets" / "showcase"
BROWSER = next(p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                           shutil.which("chrome") or "", shutil.which("chromium") or "") if p and Path(p).exists())

SHOTS = [("overview", "overview")]
SHOTS += [(f"walkthrough_step{i}", f"walkthrough-step-{i}") for i in range(1, 8)]
SHOTS += [(f"view_{v}", f"overview-view-{v}") for v in ("top", "front", "rb-01", "ll-a", "pm3")]
SHOTS += [("flow", "flow"), ("balances", "balances")]
SIZES = [(1920, 1080), (1080, 1080)]


FLAGS = ["--headless=new", "--hide-scrollbars", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
         "--blink-settings=preferredColorScheme=1", "--virtual-time-budget=6000"]


def chrome(args, w, h):
    with tempfile.TemporaryDirectory() as prof:
        return subprocess.run([BROWSER, *FLAGS, f"--user-data-dir={prof}", f"--window-size={w},{h}", *args],
                              check=True, capture_output=True, text=True, timeout=180)


def stage_top(frag, w):
    """Page y of the 3D view, as the page records it in <html data-stage-top>."""
    m = re.search(r'data-stage-top="(\d+)"', chrome(["--dump-dom", f"{PAGE}?route={frag}"], w, 1080).stdout)
    return int(m.group(1)) if m else 0


def shot(path, frag, w, h):
    top = stage_top(frag, w) - 32 if frag.startswith("overview-view-") and w == h else 0
    if top <= 0:   # whole page top: header, tabs, KPIs
        chrome([f"--screenshot={path}", f"{PAGE}?route={frag}"], w, h)
        return
    # square close-up of one unit: shoot taller, then crop to the 3D view and the card beside it
    chrome([f"--screenshot={path}", f"{PAGE}?route={frag}"], w, top + h)
    Image.open(path).crop((0, top, w, top + h)).save(path)


if __name__ == "__main__":
    pick = sys.argv[1] if len(sys.argv) > 1 else ""
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for name, frag in SHOTS:
        if not name.startswith(pick):
            continue
        for w, h in SIZES:
            p = OUT / f"showcase_{name}_{w}x{h}.png"
            shot(p, frag, w, h)
            n += 1
            print("wrote", p.name, p.stat().st_size // 1024, "kB")
    print(n, "captures in", OUT.relative_to(ROOT))

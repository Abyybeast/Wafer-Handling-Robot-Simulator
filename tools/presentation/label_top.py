"""Add station labels to the top-view renders (presentation-assets/renders/cad_top_raw_*.png -> cad_top_labelled_*.png).
Station angles come from wafer_sim/data/params.json; the view scale matches render_cad.py (ortho width, centre y = 0.05 m)."""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "presentation-assets" / "renders"
ST = json.loads((ROOT / "wafer_sim" / "data" / "params.json").read_text(encoding="utf-8"))["stations"]
ROLE = {"PM": "process chamber", "LL": "load lock"}


def font(size, bold=True):
    for f in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def label(d, xy, lines, fs):
    f1, f2 = font(fs), font(int(fs * 0.72), False)
    w = max(d.textlength(lines[0], font=f1), d.textlength(lines[1], font=f2)) + fs
    h = fs * 2.45
    x, y = xy[0] - w / 2, xy[1] - h / 2
    d.rectangle([x, y, x + w, y + h], fill=(255, 255, 255), outline=(38, 38, 38), width=2)
    d.text((xy[0], y + fs * 0.75), lines[0], font=f1, fill=(38, 38, 38), anchor="mm")
    d.text((xy[0], y + fs * 1.75), lines[1], font=f2, fill=(38, 38, 38), anchor="mm")


for name, width_m in (("1920x1080", 4.6), ("1080x1080", 2.6)):
    im = Image.open(R / f"cad_top_raw_{name}.png").convert("RGB")
    W, H = im.size
    k = W / width_m
    px = lambda x, y: (W / 2 + x * k, H / 2 - (y - 0.05) * k)
    d = ImageDraw.Draw(im)
    fs = 30 if W > 1200 else 24
    for s in ST:
        a = math.radians(s["angle_deg"]) if "angle_deg" in s else s["angle"]
        r = 0.68 if s["kind"] == "PM" else 0.60
        label(d, px(r * math.cos(a), r * math.sin(a)), [s["name"], ROLE[s["kind"]]], fs)
    label(d, px(0.02, -0.32), ["Transfer chamber", "single-arm robot, vacuum"], fs)
    d.text((16, H - 14), "Top view, chamber lids removed. CAD: project FreeCAD model (cad/).", font=font(int(fs * 0.6), False), fill=(255, 255, 255), anchor="ls")
    im.save(R / f"cad_top_labelled_{name}.png")
    print("wrote", name)

"""Plot a sheet in blueprint style: white lines and lettering on Prussian blue, ISO 128 line widths and
patterns, the sheet at true paper size. The DXF stays the standard black-on-white drawing; this is a rendering.

Run:  python cad/drawings/blueprint.py [WRH-001 ...] [--src delivered|final|base]
      -> cad/drawings/<id>/<id>_blueprint.pdf and .png
Also used by overlap reviews: crop(sid, box_mm, out_png) renders one region of the sheet.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import ezdxf  # noqa: E402
from ezdxf.addons.drawing import Frontend, RenderContext  # noqa: E402
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration, LinePolicy, LineweightPolicy  # noqa: E402
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sheet_index import SHEETS  # noqa: E402
sys.path.insert(0, str(HERE.parent))
from design import AUTHOR  # noqa: E402

SIZES = {"A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}
BLUE = "#123f6b"          # Prussian blue paper
WHITE = "#eef4fb"         # lines and lettering


def source(sid, src="delivered"):
    p = {"delivered": HERE / sid / "drawing.dxf", "final": HERE / "src" / f"{sid}_final.dxf", "base": HERE / "src" / f"{sid}_base.dxf"}[src]
    return p if p.exists() else HERE / "src" / f"{sid}_final.dxf"


def render(sid, src="delivered", style="blueprint", box=None, dpi=None, out=None):
    info = SHEETS[sid]
    W, H = SIZES[info["size"]]
    S = info["S"]
    doc = ezdxf.readfile(source(sid, src))
    if style == "blueprint":
        cfg = Configuration(line_policy=LinePolicy.ACCURATE, lineweight_policy=LineweightPolicy.ABSOLUTE, color_policy=ColorPolicy.CUSTOM,
                            custom_fg_color=WHITE, background_policy=BackgroundPolicy.CUSTOM, custom_bg_color=BLUE,
                            lineweight_scaling=1.0, min_lineweight=0.18)
    else:
        cfg = Configuration(line_policy=LinePolicy.ACCURATE, lineweight_policy=LineweightPolicy.ABSOLUTE, color_policy=ColorPolicy.BLACK,
                            background_policy=BackgroundPolicy.WHITE, lineweight_scaling=1.0, min_lineweight=0.18)
    x0, y0, x1, y1 = box if box else (0, 0, W, H)
    fig = plt.figure(figsize=((x1 - x0) / 25.4, (y1 - y0) / 25.4))
    fig.patch.set_facecolor(BLUE if style == "blueprint" else "white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor(BLUE if style == "blueprint" else "white")
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=False)
    ax.set_xlim(x0 * S, x1 * S)
    ax.set_ylim(y0 * S, y1 * S)
    ax.set_aspect("equal")
    ax.axis("off")
    if out is None:
        d = HERE / sid
        d.mkdir(exist_ok=True)
        fig.savefig(d / f"{sid}_{style}.pdf", facecolor=fig.get_facecolor(), metadata={"Author": AUTHOR})
        fig.savefig(d / f"{sid}_{style}.png", dpi=dpi or {"A3": 150, "A2": 150, "A1": 110, "A0": 80}[info["size"]], facecolor=fig.get_facecolor(),
                    metadata={"Author": AUTHOR})
        out = d / f"{sid}_{style}.png"
    else:
        fig.savefig(out, dpi=dpi or 200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def crop(sid, box, out, src="delivered", style="white", dpi=220):
    return render(sid, src=src, style=style, box=box, dpi=dpi, out=out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src = "delivered"
    if "--src" in sys.argv:
        src = sys.argv[sys.argv.index("--src") + 1]
        args = [a for a in args if a != src]
    for sid in args or list(SHEETS):
        print(sid, "->", render(sid, src=src))

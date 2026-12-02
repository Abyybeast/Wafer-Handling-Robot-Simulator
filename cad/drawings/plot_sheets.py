"""Plot the paper-space sheet of each delivered drawing (frame, title block and viewport content) to PDF and PNG.

The headless CAD engine exports model space only; ezdxf's drawing add-on renders the layout with its viewports.
Usage: python cad/drawings/plot_sheets.py  -> cad/drawings/<sheet>/<sheet>_sheet.pdf and .png (white paper, black ink)
"""
from pathlib import Path

import ezdxf
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from ezdxf.addons.drawing import Frontend, RenderContext, layout  # noqa: E402
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration, LineweightPolicy  # noqa: E402
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend  # noqa: E402

HERE = Path(__file__).resolve().parent
SIZES = {"A2": (594, 420), "A3": (420, 297)}
PORTRAIT = {"WRH-002"}

for sheet in sorted(p for p in HERE.glob("WRH-*") if p.is_dir()):
    dxf = sheet / "drawing.dxf"
    if not dxf.exists():
        continue
    doc = ezdxf.readfile(dxf)
    names = [n for n in doc.layouts.names_in_taborder() if n in SIZES]
    if not names:
        continue
    name = names[0]
    w, h = SIZES[name][::-1] if sheet.name in PORTRAIT else SIZES[name]
    psp = doc.layouts.get(name)
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK,
                        lineweight_policy=LineweightPolicy.RELATIVE, lineweight_scaling=0.6)
    fig = plt.figure(figsize=(w / 25.4, h / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ctx = RenderContext(doc)
    ctx.set_current_layout(psp)
    Frontend(ctx, MatplotlibBackend(ax), config=cfg).draw_layout(psp, finalize=True)
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.set_aspect("equal"); ax.axis("off")
    for ext, dpi in (("pdf", 72), ("png", 150)):
        fig.savefig(sheet / f"{sheet.name}_sheet.{ext}", dpi=dpi, facecolor="white")
    plt.close(fig)
    print("plotted", sheet.name, name)

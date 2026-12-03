"""Plot the delivered drawings as sheets: model space at paper size (1 drawing unit = S mm of the object), ISO 128
line widths (absolute, from the layers), ISO 128-20 line patterns, osifont lettering.

Run:  python cad/drawings/plot_sheets.py [WRH-001 ...]   -> cad/drawings/<id>/<id>_sheet.pdf and _sheet.png
"""
import json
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
SIZES = {"A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}
sys.path.insert(0, str(HERE))
from sheet_index import SHEETS as _IDX  # noqa: E402
sys.path.insert(0, str(HERE.parent))
from design import AUTHOR  # noqa: E402
SHEETS = {k: (v["size"], v["S"]) for k, v in _IDX.items()}


def plot(sid):
    size, S = SHEETS[sid]
    W, H = SIZES[size]
    src = HERE / sid / "drawing.dxf"
    if not src.exists():
        src = HERE / "src" / f"{sid}_final.dxf"
    doc = ezdxf.readfile(src)
    cfg = Configuration(line_policy=LinePolicy.ACCURATE, lineweight_policy=LineweightPolicy.ABSOLUTE, color_policy=ColorPolicy.BLACK,
                        background_policy=BackgroundPolicy.WHITE, lineweight_scaling=1.0, min_lineweight=0.18)
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=False)
    ax.set_xlim(0, W * S)
    ax.set_ylim(0, H * S)
    ax.set_aspect("equal")
    ax.axis("off")
    out = HERE / sid
    out.mkdir(exist_ok=True)
    fig.savefig(out / f"{sid}_sheet.pdf", metadata={"Author": AUTHOR})
    fig.savefig(out / f"{sid}_sheet.png", dpi={"A3": 150, "A2": 150, "A1": 110, "A0": 80}[size], metadata={"Author": AUTHOR})
    plt.close(fig)
    print(sid, "->", out / f"{sid}_sheet.pdf")


if __name__ == "__main__":
    for sid in sys.argv[1:] or list(SHEETS):
        plot(sid)

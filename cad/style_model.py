"""Colours, transparency and display mode of cad/WaferRobotCell.FCStd, set through the FreeCAD GUI and saved.

build_model.py runs in freecadcmd, which has no view providers, so the colours are applied here, in the GUI, where
FreeCAD writes its own GuiDocument.xml (a hand-written one is not read by FreeCAD 1.0).

Run after build_model.py:
  Linux, headless:  xvfb-run -a freecad cad/style_model.py
  Windows:          "C:\\Program Files\\FreeCAD 1.0\\bin\\freecad.exe" cad\\style_model.py
                    (or Macro > Macros... > Execute in an open FreeCAD with cwd at the repository root)
Environment:
  STYLE_SHOTS=<dir>   also save isometric, front, top and right views (PNG, 1800 x 1200) into <dir>
  STYLE_NO_QUIT=1     leave FreeCAD open afterwards
"""
import os
import sys

import FreeCAD as App
import FreeCADGui as Gui
import PartGui  # noqa: F401  (Part view providers; without it the parts get a generic one with no colour)

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "cad")
sys.path.insert(0, HERE)
import design  # noqa: E402

MAT = design.MATERIALS
LINK_COLOURS = {"upper_arm": "#5b8fc7", "forearm": "#86b5e0"}   # the two arm links told apart in the views
SEE_THROUGH = {"Glass-BF33": 60}                                 # percent
LID_SEE_THROUGH = 70     # transfer-chamber lid: the robot under it stays visible in the default view


def rgb(hexcol):
    return tuple(int(hexcol[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def style(doc):
    for o in doc.Objects:                                  # containers shown, so their children can be
        if o.TypeId in ("App::Part", "App::DocumentObjectGroup") and o.ViewObject is not None:
            o.ViewObject.Visibility = True
    n = 0
    for o in doc.Objects:
        if o.TypeId != "Part::Feature" or not hasattr(o, "SimGroup") or o.ViewObject is None:
            continue        # App::Part containers also carry a Material property
        mat = o.Material
        col = MAT.get(mat, {}).get("color", "#b0b0b0")
        grp = getattr(o, "SimGroup", "")
        if grp in LINK_COLOURS and mat == "Al6061-T6":
            col = LINK_COLOURS[grp]
        vo = o.ViewObject
        vo.Visibility = True
        vo.ShapeColor = rgb(col)
        vo.LineColor = (0.18, 0.2, 0.22)
        vo.LineWidth = 1.0
        vo.DisplayMode = "Flat Lines"
        t = SEE_THROUGH.get(mat, 0)
        if o.Name == "tc_lid":
            t = LID_SEE_THROUGH
        vo.Transparency = t
        n += 1
    return n


def shots(doc, out):
    os.makedirs(out, exist_ok=True)
    v = Gui.getDocument(doc.Name).activeView()
    for name, f in (("iso", v.viewIsometric), ("front", v.viewFront), ("top", v.viewTop), ("right", v.viewRight)):
        f()
        v.fitAll()
        v.saveImage(os.path.join(out, f"fc_{name}.png"), 1800, 1200, "White")


def main():
    path = os.path.join(HERE, "WaferRobotCell.FCStd")
    doc = App.openDocument(path)
    Gui.ActiveDocument = Gui.getDocument(doc.Name)
    n = style(doc)
    doc.CreatedBy = doc.LastModifiedBy = design.AUTHOR
    v = Gui.ActiveDocument.activeView()
    v.viewIsometric()
    v.fitAll()
    doc.save()
    print(f"styled {n} parts; saved {path}", flush=True)
    if os.environ.get("STYLE_SHOTS"):
        shots(doc, os.environ["STYLE_SHOTS"])
        print("views saved to", os.environ["STYLE_SHOTS"], flush=True)
    if not os.environ.get("STYLE_NO_QUIT"):
        App.closeDocument(doc.Name)
        os._exit(0)


main()

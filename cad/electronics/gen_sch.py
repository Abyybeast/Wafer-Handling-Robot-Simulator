"""Write the KiCad 7 schematic of the WRH-E01 board from netlist.py (one A0 sheet, blocks by function).

Every pin gets a net label at its connection point (or a no-connect flag); parts are packed per block so that no
symbol, pin, label or field overlaps another (checked here on the computed boxes, and later on the exported
drawing). The netlist that KiCad reads back from this file is compared with netlist.py (verify.py).

Run:  python cad/electronics/gen_sch.py   -> cad/electronics/wrh-e01/wrh-e01.kicad_sch (+ .kicad_pro)
"""
from __future__ import annotations

import copy
import json
import math
import os
import sys
import uuid

from kiutils.items.common import Effects, Font, Justify, Position, Property
from kiutils.items.schitems import LocalLabel, NoConnect, SchematicSymbol, SymbolProjectInstance, SymbolProjectPath
from kiutils.schematic import Schematic
from kiutils.symbol import SymbolLib

import netlist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from design import AUTHOR  # noqa: E402  (cad/design.py: the one name for every credit field)
OUT = os.path.join(HERE, "wrh-e01")
LIBDIR = "/usr/share/kicad/symbols"
G = 1.27                      # schematic grid
PROJECT = "wrh-e01"

BLOCKS = [  # title, part filter
    ("POWER INPUT AND REGULATORS", lambda r: r.startswith(("J1", "F1", "D1", "U8", "U9", "U10", "L8", "L9", "L10", "FB1", "D5"))),
    ("MICROCONTROLLER", lambda r: r in ("U1", "Y1", "J10")),
    ("THETA-1 MOTOR AND Z BRAKE  (DRV8412 U2)", lambda r: r in ("U2", "J2", "J4")),
    ("THETA-2 MOTOR  (DRV8412 U3)", lambda r: r in ("U3", "J3", "J5")),
    ("Z STEPPER  (DRV8412 U4)", lambda r: r in ("U4",)),
    ("ENCODERS (BiSS-C), CAN FD, Z SENSORS", lambda r: r in ("U5", "U6", "J6", "J7", "U7", "J8", "J9", "JP1", "J11", "D2", "D3", "D4")),
]
_cache = {}


def lib_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib not in _cache:
        _cache[lib] = SymbolLib.from_file(os.path.join(LIBDIR, lib + ".kicad_sym"))
    L = _cache[lib]
    sym = next(s for s in L.symbols if s.entryName == name)
    if sym.extends:                                   # flatten a derived symbol onto its parent
        parent = copy.deepcopy(next(s for s in L.symbols if s.entryName == sym.extends))
        parent.entryName = name
        for u in parent.units:
            u.entryName = name
        keep = {p.key: p for p in sym.properties}
        parent.properties = [keep.get(p.key, p) for p in parent.properties] + [p for k, p in keep.items() if k not in {q.key for q in parent.properties}]
        parent.extends = None
        sym = parent
    s = copy.deepcopy(sym)
    s.libraryNickname = lib
    return s


def pins_of(sym):
    out = {}
    for u in [sym] + list(sym.units):
        for p in getattr(u, "pins", []) or []:
            out[p.number] = (p.position.X, p.position.Y, p.position.angle or 0.0, p.length)
    return out


def body_box(sym):
    xs, ys = [], []
    for u in [sym] + list(sym.units):
        for g in getattr(u, "graphicItems", []) or []:
            for attr in ("start", "end", "center"):
                p = getattr(g, attr, None)
                if p is not None and hasattr(p, "X"):
                    xs.append(p.X)
                    ys.append(p.Y)
            for p in getattr(g, "points", []) or []:
                xs.append(p.X)
                ys.append(p.Y)
    for (x, y, a, L) in pins_of(sym).values():
        xs.append(x)
        ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (-2.54, -2.54, 2.54, 2.54)


def label_len(t):
    return len(t) * 1.27 * 0.72 + 2.2


def eff(size=1.27, justify=None, hide=False):
    e = Effects(font=Font(height=size, width=size))
    if justify:
        e.justify = Justify(horizontally=justify)
    e.hide = hide
    return e


def symbol_extent(part, sym):
    """Box (x0, y0, x1, y1) in schematic coordinates relative to the symbol origin, with labels and fields."""
    bx0, by0, bx1, by1 = body_box(sym)
    x0, x1, y0, y1 = bx0, bx1, -by1, -by0                 # library y is up, schematic y is down
    for num, (px, py, a, L) in pins_of(sym).items():
        net = part["pins"].get(num)
        ll = label_len(net) if net and not netlist.is_nc(net) else 1.5
        sx, sy = px, -py
        a = round(a) % 360
        if a == 0:
            x0 = min(x0, sx - ll)
        elif a == 180:
            x1 = max(x1, sx + ll)
        elif a == 90:
            y1 = max(y1, sy + ll)
        else:
            y0 = min(y0, sy - ll)
    small = part["lib"].startswith("Device:") or part["lib"].startswith(("Jumper:", "Mechanical:"))
    horiz = any(round(a) % 180 == 0 for (_, _, a, _) in pins_of(sym).values())
    if small and horiz:
        y0 -= 3.8
        y1 += 3.8
        w = 1.27 * 0.72 * max(len(part["ref"]), len(part["value"])) / 2 + 0.5
        x0, x1 = min(x0, -w), max(x1, w)
    elif small:
        x1 = max(x1, bx1 + 2.54 + 1.27 * 0.72 * max(len(part["ref"]), len(part["value"])) + 1.0)
    else:
        y0 -= 3.2
        y1 += 3.2
    return (x0 - 1.27, y0 - 1.27, x1 + 1.27, y1 + 1.27)


def snap(v):
    return round(v / G) * G


def build():
    parts = netlist.build()
    byref = {p["ref"]: p for p in parts}
    syms = {p["ref"]: lib_symbol(p["lib"]) for p in parts}
    # assign parts to blocks (passives follow the block of the IC they connect to most)
    owner = {}
    for title, f in BLOCKS:
        for p in parts:
            if f(p["ref"]):
                owner[p["ref"]] = title
    net_owner = {}
    for p in parts:
        if p["ref"] in owner:
            for n in p["pins"].values():
                if n not in ("GND", "+3V3", "+24V", "+12V", "+5V", "+3V3A"):
                    net_owner.setdefault(n, owner[p["ref"]])
    last = BLOCKS[0][0]
    for p in parts:                                     # passives belong to the circuit they were written with
        if p["ref"] in owner:
            last = owner[p["ref"]]
            continue
        sig = [net_owner[n] for n in p["pins"].values() if n in net_owner]
        owner[p["ref"]] = max(set(sig), key=sig.count) if sig else last
    # pack: big parts first in each block, rows of a block width
    placed, blocks_out = {}, []
    BW = {b[0]: 378.0 for b in BLOCKS}
    for title, _ in BLOCKS:
        order = {p["ref"]: i for i, p in enumerate(parts)}          # creation order keeps each circuit together
        refs = sorted([r for r in byref if owner[r] == title], key=lambda r: order[r])
        x, y, row_h = 0.0, 12.0, 0.0
        boxes = []
        for r in refs:
            ex = symbol_extent(byref[r], syms[r])
            w, h = ex[2] - ex[0], ex[3] - ex[1]
            if x + w > BW[title] and x > 0:
                x, y, row_h = 0.0, y + row_h + 2.54, 0.0
            ox, oy = snap(x - ex[0]), snap(y - ex[1])
            placed[r] = [title, ox, oy, ex]
            boxes.append((ox + ex[0], oy + ex[1], ox + ex[2], oy + ex[3]))
            x += w + 2.54
            row_h = max(row_h, h)
        blocks_out.append((title, BW[title], y + row_h + 4.0))
    # blocks on the sheet: three columns
    cols = [[0, 1, 5], [2, 3, 4]]
    col_x, sheet_h, origin = 25.4, 0.0, {}
    for col in cols:
        yy = 25.4
        for bi in col:
            title, bw, bh = blocks_out[bi]
            origin[title] = (col_x, yy)
            yy += bh + 12.0
        sheet_h = max(sheet_h, yy)
        col_x += max(blocks_out[bi][1] for bi in col) + 25.0
    sheet_w = col_x
    return parts, byref, syms, placed, blocks_out, origin, (sheet_w, sheet_h)


def write():
    parts, byref, syms, placed, blocks_out, origin, (sw, sh_) = build()
    os.makedirs(OUT, exist_ok=True)
    sch = Schematic.create_new()
    sch.version = 20230121
    sch.generator = "eeschema"
    root_uuid = str(uuid.uuid4())
    sch.uuid = root_uuid
    from kiutils.items.common import PageSettings
    paper = "A1" if sw <= 841 and sh_ <= 594 else "A0" if sw <= 1189 and sh_ <= 841 else "User"
    sch.paper = PageSettings(paperSize=paper)
    if paper == "User":
        sch.paper.width, sch.paper.height = math.ceil(sw / 10) * 10, math.ceil(sh_ / 10) * 10
    from kiutils.items.common import TitleBlock
    sch.titleBlock = TitleBlock()
    sch.titleBlock.title = "WRH-E01 AXIS CONTROLLER"
    sch.titleBlock.company = AUTHOR
    sch.titleBlock.revision = "A"
    sch.titleBlock.date = "2026-12-02"
    sch.titleBlock.comments = {1: "KBM-35 / KBM-25 drives, Z stepper and brake, BiSS-C encoders, CAN FD",
                               2: "Generated from cad/electronics/netlist.py; netlist checked against the source (verify.py)"}
    seen = set()
    for p in parts:
        s = syms[p["ref"]]
        key = p["lib"]
        if key not in seen:
            seen.add(key)
            ls = copy.deepcopy(s)
            ls.libraryNickname = p["lib"].split(":")[0]
            if p["ref"] == "J10":                        # SWD connector: pin numbers sit on the pin names
                ls.hidePinNumbers = True
            sch.libSymbols.append(ls)
    boxes = []
    for p in parts:
        title, ox, oy, ex = placed[p["ref"]]
        bx, by = origin[title]
        X, Y = snap(bx + ox), snap(by + oy)
        s = syms[p["ref"]]
        bb = body_box(s)
        small = p["lib"].startswith(("Device:", "Jumper:", "Mechanical:"))
        props = []
        horiz = any(round(a) % 180 == 0 for (_, _, a, _) in pins_of(s).values())
        if small and horiz:                     # pins left and right: fields above and below the body, clear of the labels
            props += [Property("Reference", p["ref"], 0, Position(X, Y - bb[3] - 1.9, 0), eff()),
                      Property("Value", p["value"], 1, Position(X, Y - bb[1] + 1.9, 0), eff())]
        elif small:
            rx = X + bb[2] + 2.54
            props += [Property("Reference", p["ref"], 0, Position(rx, Y - 1.27, 0), eff(justify="left")),
                      Property("Value", p["value"], 1, Position(rx, Y + 1.27, 0), eff(justify="left"))]
        else:
            props += [Property("Reference", p["ref"], 0, Position(X + ex[0] + 1.27, Y + ex[1] + 2.6, 0), eff(justify="left")),
                      Property("Value", p["value"], 1, Position(X + ex[0] + 1.27, Y + ex[3] - 1.6, 0), eff(justify="left"))]
        props += [Property("Footprint", p["fp"], 2, Position(X, Y, 0), eff(hide=True)),
                  Property("Datasheet", "", 3, Position(X, Y, 0), eff(hide=True)),
                  Property("MPN", p["mpn"], 4, Position(X, Y, 0), eff(hide=True)),
                  Property("Source", p["src"], 5, Position(X, Y, 0), eff(hide=True))]
        pins = pins_of(s)
        ss = SchematicSymbol(libraryNickname=p["lib"].split(":")[0], entryName=p["lib"].split(":")[1], position=Position(X, Y, 0), unit=1,
                             inBom=True, onBoard=True, uuid=str(uuid.uuid4()), properties=props,
                             pins={n: str(uuid.uuid4()) for n in pins})
        ss.instances = [SymbolProjectInstance(name=PROJECT, paths=[SymbolProjectPath(sheetInstancePath="/" + root_uuid, reference=p["ref"], unit=1)])]
        sch.schematicSymbols.append(ss)
        done = set()
        for num, (px, py, a, L) in pins.items():
            net = p["pins"].get(num)
            cx, cy = X + px, Y - py
            if (round(cx, 3), round(cy, 3)) in done:          # stacked pins: one label or flag
                continue
            done.add((round(cx, 3), round(cy, 3)))
            if net is None or netlist.is_nc(net):
                sch.noConnects.append(NoConnect(position=Position(cx, cy), uuid=str(uuid.uuid4())))
                continue
            a = round(a) % 360
            ang, just = {0: (180, "right"), 180: (0, "left"), 90: (270, "right"), 270: (90, "left")}[a]
            sch.labels.append(LocalLabel(text=net, position=Position(cx, cy, ang), effects=eff(justify=just), uuid=str(uuid.uuid4())))
        boxes.append((p["ref"], X + ex[0], Y + ex[1], X + ex[2], Y + ex[3]))
    # block titles
    from kiutils.items.schitems import Text
    for title, bw, bh in blocks_out:
        bx, by = origin[title]
        sch.texts.append(Text(text=title, position=Position(bx, by + 4.0, 0), effects=eff(size=3.0, justify="left"), uuid=str(uuid.uuid4())))
        boxes.append(("title:" + title, bx, by, bx + len(title) * 3.0 * 0.75, by + 6.0))
    sch.sheetInstances = []
    from kiutils.items.schitems import HierarchicalSheetInstance
    sch.sheetInstances.append(HierarchicalSheetInstance(instancePath="/", page="1"))
    path = os.path.join(OUT, PROJECT + ".kicad_sch")
    sch.to_file(path)
    pro = {"meta": {"filename": PROJECT + ".kicad_pro", "version": 1}, "sheets": [[root_uuid, ""]]}
    with open(os.path.join(OUT, PROJECT + ".kicad_pro"), "w") as fh:
        json.dump(pro, fh, indent=2)
    # overlap check of the computed boxes
    clash = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                clash.append((a[0], b[0]))
    print(f"schematic: {len(parts)} parts, sheet {paper} ({sw:.0f} x {sh_:.0f} mm), box clashes: {clash[:10]}")
    return path, clash


if __name__ == "__main__":
    write()

#!/usr/bin/env python3
"""Legibility check of the schematic: KiCad writes every text of the plotted PDF also as searchable text;
pdftotext -bbox gives each word's box. Two words whose boxes overlap by more than 15 % of the smaller one,
or a word that leaves the drawing frame, are findings.

Run:  python3 cad/electronics/sch_check.py [pdf]   (default: wrh-e01/wrh-e01.pdf, exported by kicad-cli)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def words(pdf):
    html = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True).stdout
    page = re.search(r'<page width="([\d.]+)" height="([\d.]+)"', html)
    W, H = float(page.group(1)), float(page.group(2))
    out = []
    for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', html):
        x0, y0, x1, y1 = (float(m.group(i)) for i in range(1, 5))
        out.append((x0, y0, x1, y1, m.group(5)))
    return out, W, H


def check(pdf):
    ws, W, H = words(pdf)
    pt = 25.4 / 72.0
    find = []
    for i, a in enumerate(ws):
        for b in ws[i + 1:]:
            ix = min(a[2], b[2]) - max(a[0], b[0])
            iy = min(a[3], b[3]) - max(a[1], b[1])
            if ix <= 0 or iy <= 0:
                continue
            small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
            if ix * iy > 0.15 * small:
                find.append({"a": a[4], "b": b[4], "at_mm": [round(max(a[0], b[0]) * pt, 1), round(max(a[1], b[1]) * pt, 1)]})
    m = 10.0 / pt                                    # frame 10 mm inside the sheet edge
    for a in ws:
        if a[0] < m or a[1] < m or a[2] > W - m or a[3] > H - m:
            if not re.fullmatch(r"[A-Z0-9]{1,2}", a[4]):  # zone letters and numbers sit in the border
                find.append({"a": a[4], "b": "frame", "at_mm": [round(a[0] * pt, 1), round(a[1] * pt, 1)]})
    return ws, find


if __name__ == "__main__":
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "wrh-e01" / "wrh-e01.pdf"
    ws, f = check(pdf)
    print(f"{pdf.name}: {len(ws)} words, {len(f)} findings")
    for x in f[:40]:
        print("  ", x)
    json.dump({"words": len(ws), "findings": f}, open(pdf.with_suffix(".overlap.json"), "w"), indent=1)
    sys.exit(1 if f else 0)

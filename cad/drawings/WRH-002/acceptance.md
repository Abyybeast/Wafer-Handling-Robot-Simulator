# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 9 | 9 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| B1 | distance | 315 mm | 315 | +0 | verification_epsilon | pass | 6F, 73 | document=cad/design.py, label=bl_x0 = -225, bl_xt = 90 from the wafer centre: blade length 315 |
| B2 | distance | 256 mm | 256 | +0 | verification_epsilon | pass | 6D, 6E | document=cad/design.py, label=bl_w = 256 |
| B3 | distance | 194 mm | 194 | +0 | verification_epsilon | pass | 71, 72 | document=cad/design.py, label=bl_gap = 194 |
| B4 | count | exactly 3 | 3 | +0 | verification_epsilon | pass | 7D, 81, 82 | document=cad/design.py, label=3 pad pockets, pad_d = 8 |
| B5 | distance | 225.167 mm | 225.167 | +4.0115e-09 | verification_epsilon | pass | 81, 82 | document=cad/design.py, label=r_pad = 130, pads 120 deg apart: chord 2 r_pad sin 60 = 225.17 |
| B6 | count | exactly 2 | 2 | +0 | verification_epsilon | pass | 7F, 85 | document=cad/design.py, label=2 dowel holes 3 H7 (datums B, C) |
| B7 | count | exactly 4 | 4 | +0 | verification_epsilon | pass | 7E, 80, 83, 84 | document=cad/design.py, label=4 clamp holes 3.4 (M3) |
| B8 | distance | 2.5 mm | 2.5 | +0 | verification_epsilon | pass | 4F, 50 | document=cad/design.py, label=bl_t = 2.5 |
| B9 | distance | 63.9062 mm | 63.9062 | +0 | verification_epsilon | pass | 82, 85 | document=cad/design.py, label=d_w - r_pad = 60 from the dowel line; dowel at y = 22: pad 1 to dowel B = 63.91 |

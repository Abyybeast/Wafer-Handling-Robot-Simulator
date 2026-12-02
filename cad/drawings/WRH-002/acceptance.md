# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 8 | 8 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| B1 | count | exactly 3 | 3 | +0 | verification_epsilon | pass | 6E, 6F, 70 | document=cad/design.py, label=3 contact pads, pad_d = 8 |
| B2 | distance | 150 mm | 150 | +0 | verification_epsilon | pass | 7F, 80 | document=cad/design.py, label=d_w = 150 (wrist axis to wafer centre) |
| B3 | distance | 130 mm | 130 | +0 | verification_epsilon | pass | 80, 88 | document=cad/design.py, label=r_pad = 130, pad at 180 deg |
| B4 | distance | 130 mm | 130 | +0 | verification_epsilon | pass | 80, 8B | document=cad/design.py, label=r_pad = 130, pad at +60 deg |
| B5 | distance | 256 mm | 256 | +0 | verification_epsilon | pass | 60, 67 | document=cad/design.py, label=bl_w = 256 |
| B6 | distance | 194 mm | 194 | +0 | verification_epsilon | pass | 68, 6C | document=cad/design.py, label=bl_gap = 194 |
| B7 | distance | 2.5 mm | 2.5 | +0 | verification_epsilon | pass | 73, 74 | document=cad/design.py, label=bl_t = 2.5 |
| B8 | count | exactly 6 | 6 | +0 | verification_epsilon | pass | 61, 62, 65, 66, 69, 6D | document=cad/build_model.py, label=convex corners rounded R6 |

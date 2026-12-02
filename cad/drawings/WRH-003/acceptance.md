# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 5 | 5 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| L1 | distance | 300 mm | 300 | +0 | verification_epsilon | pass | EA, F2 | document=cad/design.py, label=L1 = 300 (joint axis to joint axis) |
| L2 | distance | 27 mm | 27 | +0 | verification_epsilon | pass | 74, 76 | document=cad/design.py, label=ua_h - cover 3 = 27 (tray height, section A-A) |
| L3 | count | exactly 8 | 8 | +0 | verification_epsilon | pass | CD, CE, CF, D0, E3, E4, E5, E6 | document=cad/design.py, label=8 cover screw holes M4 (drill 3.3) |
| L4 | count | exactly 6 | 6 | +0 | verification_epsilon | pass | 53, 54, 55, 59, 5A, 5B | document=cad/design.py, label=6 x 4.5 on PCD 68 (theta-1 shaft flange) |
| L5 | diameter | 42 mm | 42 | +0 | verification_epsilon | pass | F1 | document=cad/design.py, label=61806 bearing seat D = 42 (ISO 15) |

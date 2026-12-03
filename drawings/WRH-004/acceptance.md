# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 5 | 5 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| L1 | distance | 300 mm | 300 | +0 | verification_epsilon | pass | AA, AC | document=cad/design.py, label=L2 = 300 (joint axis to joint axis) |
| L2 | distance | 17 mm | 17 | +0 | verification_epsilon | pass | 4F, 51 | document=cad/design.py, label=fa_h - cover 3 = 17 (tray height, section A-A) |
| L3 | count | exactly 5 | 5 | +0 | verification_epsilon | pass | 97, 98, 99, 9A, A8 | document=cad/design.py, label=5 cover screw holes M4 (drill 3.3) |
| L4 | diameter | 32 mm | 32 | +0 | verification_epsilon | pass | AC | document=cad/design.py, label=61804 bearing seat D = 32 (ISO 15) |
| L5 | distance | 30 mm | 30 | +0 | verification_epsilon | pass | 55, 56 | document=cad/design.py, label=spigot 30 = 61806 bore (ISO 15) |

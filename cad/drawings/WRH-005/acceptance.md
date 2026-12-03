# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 4 | 4 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| E1 | distance | 300 mm | 300 | +0 | verification_epsilon | pass | 344, 357 | document=cad/design.py, label=L1 = 300 (shoulder to elbow axis) |
| E2 | distance | 300 mm | 300 | +0 | verification_epsilon | pass | 357, 35E | document=cad/design.py, label=L2 = 300 (elbow to wrist axis) |
| E3 | distance | 190 mm | 190 | +0 | verification_epsilon | pass | 35E, 505 | document=cad/design.py, label=d_w = 190 (wrist axis to wafer centre) |
| E4 | distance | 110 mm | 110 | +0 | verification_epsilon | pass | 4FF, 502 | document=cad/design.py, label=z_tp = 110 (transfer plane above the chamber floor) |

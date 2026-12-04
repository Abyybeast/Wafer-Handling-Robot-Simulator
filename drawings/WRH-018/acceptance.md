# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 2 | 2 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| C1 | distance | 190 mm | 190 | +0 | verification_epsilon | pass | 68, 69 | document=cad/design.py, label=electronics box width 190 (board 170 + 20, cad/drive.py box_size), plan B-B |
| C2 | distance | 160 mm | 160 | +0 | verification_epsilon | pass | 133, 134 | document=cad/design.py, label=cab_tbox height 160 (z -300 ... -140), view A |

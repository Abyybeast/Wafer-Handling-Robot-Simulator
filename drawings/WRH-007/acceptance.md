# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 3 | 3 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| H1 | distance | 260 mm | 260 | +0 | verification_epsilon | pass | 7A, 7B | document=cad/design.py, label=drive_d = 260 (flange OD) |
| H2 | distance | 480 mm | 480 | +0 | verification_epsilon | pass | 5A, BC | document=cad/design.py, label=housing height 480 (floor to bottom plate) |
| H3 | count | exactly 8 | 8 | +0 | verification_epsilon | pass | 240, 241, 243, 244, 245, 246, 247, 248 | document=cad/design.py, label=8 flange screw holes 9 (ISO 4762 M8, PCD 236) |

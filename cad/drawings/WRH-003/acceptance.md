# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 8 | 8 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| A1 | distance | 300 mm | 300 | +0 | verification_epsilon | pass | 76, 7A | document=cad/design.py, label=L1 = 300 (shoulder to elbow) |
| A2 | distance | 300 mm | 300 | +0 | verification_epsilon | pass | 9C, A0 | document=cad/design.py, label=L2 = 300 (elbow to wrist) |
| A3 | distance | 90 mm | 90 | +0 | verification_epsilon | pass | 61, 64 | document=cad/design.py, label=ua_w = 90 |
| A4 | distance | 70 mm | 70 | +0 | verification_epsilon | pass | 86, 89 | document=cad/design.py, label=fa_w = 70 |
| A5 | distance | 30 mm | 30 | +0 | verification_epsilon | pass | 69, 6B | document=cad/design.py, label=ua_h = 30 (front view) |
| A6 | distance | 22 mm | 22 | +0 | verification_epsilon | pass | 8D, 8F | document=cad/design.py, label=fa_h = 22 (front view) |
| A7 | distance | 4 mm | 4 | +0 | verification_epsilon | pass | 70, 71 | document=cad/design.py, label=ua_t = 4 (section A-A) |
| A8 | distance | 3 mm | 3 | +0 | verification_epsilon | pass | 96, 97 | document=cad/design.py, label=fa_t = 3 (section B-B) |

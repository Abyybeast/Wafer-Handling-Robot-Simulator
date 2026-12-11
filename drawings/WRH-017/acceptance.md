# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 3 | 3 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| F1 | distance | 1600 mm | 1600 | +0 | verification_epsilon | pass | 4F, 50 | document=cad/design.py, label=efem_w = 1600 (outside width of the enclosure, plan B-B) |
| F2 | distance | 505 mm | 505 | +0 | verification_epsilon | pass | 58, 5A | document=cad/design.py, label=efem_lp_pitch = 505 (left edges of load ports 2 and 3, plan B-B) |
| F3 | distance | 426 mm | 426 | +0 | verification_epsilon | pass | 7F, 80 | document=cad/design.py, label=efem_foup_w = 426 (FOUP on load port 2, plan B-B; Entegris A300) |

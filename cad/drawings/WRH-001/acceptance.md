# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 7 | 7 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| R1 | distance | 680 mm | 680 | -1.13687e-13 | verification_epsilon | pass | 13B, 145 | document=cad/design.py, label=r_st = 680 (robot axis to PM3 station) |
| R2 | diameter | 298 mm | 298 | +0 | verification_epsilon | pass | D9 | document=cad/design.py, label=chuck_d = 298 (PM1) |
| R3 | count | exactly 2 | 2 | +0 | verification_epsilon | pass | D9, DA | label=PM1 and PM3 chucks visible; PM2 chuck under the wafer on the blade |
| R4 | radius | 350 mm | 350 | +0 | verification_epsilon | pass | 146 | document=cad/design.py, label=swing envelope r_ret + wafer_d / 2 = 350 |
| R5 | distance | 336 mm | 336 | +0 | verification_epsilon | pass | 67, 6D | document=SMC XGTP 300 mm slit valve datasheet, label=opening width 336 (PM2 port in the TC wall) |
| R6 | distance | 110 mm | 110 | +0 | verification_epsilon | pass | 166, 219 | document=cad/design.py, label=transfer plane z_tp = 110 above the TC floor (section A-A) |
| R7 | distance | 50 mm | 50 | +0 | verification_epsilon | pass | 15F, 163 | document=SMC XGTP 300 mm slit valve datasheet, label=opening height 50 (section A-A) |

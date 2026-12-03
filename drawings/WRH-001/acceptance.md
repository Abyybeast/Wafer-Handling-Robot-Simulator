# Acceptance report

Status: **pass** - accepted: **yes**

| required | pass | fail | unknown | unsupported | ambiguous |
|---:|---:|---:|---:|---:|---:|
| 5 | 5 | 0 | 0 | 0 | 0 |

| id | quantity | target | measured | delta | basis | status | handles | source |
|---|---|---|---:|---:|---|---|---|---|
| G1 | distance | 1293.44 mm | 1293.44 | +3.85915e-08 | verification_epsilon | pass | 2E8, 32D | document=cad/design.py, label=r_st = 680, stations 144 deg apart (PM1, PM3): 2 r_st sin 72 = 1293.4 |
| G2 | count | exactly 2 | 2 | +0 | verification_epsilon | pass | 2E8, 32D | document=cad/design.py, label=edge rings 340 visible in full in PM1 and PM3 (PM2 under the robot) |
| G3 | distance | 336 mm | 336 | +0 | verification_epsilon | pass | 13A, 13B | document=cad/design.py, label=SMC XGTP 300 mm slit valve opening 336 (PM2 port in the TC wall) |
| G4 | radius | 350 mm | 350 | +0 | verification_epsilon | pass | 907 | document=cad/design.py, label=swing envelope r_ret + wafer_d / 2 = 350 |
| G5 | distance | 50 mm | 50 | +0 | verification_epsilon | pass | 52E, 530 | document=cad/design.py, label=SMC XGTP slit opening height 50 (TC wall at PM2, section A-A) |

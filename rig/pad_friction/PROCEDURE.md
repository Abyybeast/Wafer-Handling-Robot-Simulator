# Pad friction rig: static friction of a wafer on the end-effector pads

Status: procedure and analysis script ready, **no measurement yet**. Until there is one, the model uses
mu_s = 0.30 from US 9,698,035 B2 (`wafer_sim/data/params.json`, row `mu_s`, source class `patent`).
Every slip margin in the model scales with this number, and `studies/run_all.py` (fig14) shows what it is
worth in throughput: 135.7 WPH at mu_s = 0.15, 139.6 WPH at 0.30, flat above 0.33 (single-arm, slip-aware
planner, PM-bound at 60 s recipes).

## Method: tilting plane

The blade with its three pads is tilted slowly about a horizontal axis until a wafer resting on the pads
starts to slide. At that angle theta the friction force equals the downhill weight component, so

    mu_s = tan(theta)

The wafer mass cancels. A tilting plane measures static friction at the normal force of a resting wafer,
which is the load case of the blade (no clamping, gravity only).

## Equipment

| Item | Requirement | Why |
|---|---|---|
| Blade | a production blade with its three pads, or a coupon with the same pad material and finish | the number belongs to this pad on this wafer |
| Wafers | 300 mm prime Si, backside as received (no film), at least 3 wafers | the pad touches the backside |
| Tilt stage | 0 to 45 deg, driven by a screw or motor at <= 0.5 deg/s, rigid, no backlash at the hinge | slow tilt keeps the slide quasi-static |
| Angle sensor | digital inclinometer on the blade, resolution 0.05 deg or better | 0.05 deg at 17 deg is 0.3 % of mu |
| Slide detection | dial indicator or laser sensor against the wafer edge, or video at 60 fps | the angle is read at first motion, not when the wafer falls |
| Environment | clean room or laminar flow bench; for vacuum values, the same rig inside a vacuum chamber | adsorbed water raises friction in air; the robot works in vacuum |
| Gloves, tweezers, IPA wipes | | skin oil on a pad changes mu |

## Pad conditions

1. **New**: pads as delivered, wiped with IPA, dried 10 min.
2. **Worn**: pads after the end-of-life wear for this design (number of pick/place cycles from the maintenance
   plan). If no worn pads exist yet, wear coupons by sliding a wafer over them under the wafer weight and
   log the number of strokes; label the result as accelerated wear.

## Steps (for each pad condition)

1. Level the stage (inclinometer reads 0.00 +/- 0.05 deg) and zero the inclinometer.
2. Place a wafer on the pads with the notch at a fixed position, centred to 0.5 mm.
3. Tilt at <= 0.5 deg/s. Stop at the first wafer motion > 0.1 mm. Write down the angle.
4. Return to 0 deg, lift the wafer off, put it back (new contact), repeat.
5. Take **at least 10 trials per condition**, spread over 3 wafers and 2 notch positions (0 and 120 deg).
6. Record each trial in `measurements.csv` (format below). Do not drop outliers by hand; the script flags
   them.

## Data file

`measurements.csv`, one row per trial:

    condition,trial,wafer,notch_deg,angle_deg,environment,date,operator,notes
    new,1,W01,0,16.9,air,2027-01-15,ACK,

`condition` is `new` or `worn` (other names are accepted and reported separately). `environment` is `air`
or `vacuum`.

## Analysis

    python rig/pad_friction/mu_from_tilt.py rig/pad_friction/measurements.csv

The script computes mu = tan(theta) per trial and, per condition: n, mean, standard deviation, the
coefficient of variation, and the design value

    mu_design = mean - 2 sigma

(about the 2.3 % lower tail for a normal spread). It refuses a condition with fewer than 10 trials and flags
trials more than 3 sigma from the mean. It writes `results.json` beside the CSV.

## Using the result

The design value of the **worn** condition goes into `params.json`, row `mu_s`, with the source class
`measured` and a reference to the CSV. The new-pad value is kept for the pad-wear fault scenario (the drop
from new to worn is the `f_mu_drop` scenario value). Then run `python -m pytest`, `python studies/run_all.py`
and `python web/build.py` so that every slip margin, the planner limit and the report are recomputed.

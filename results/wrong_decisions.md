# Wrong decisions and operator pauses

Every case from the last harness run, kept on purpose. Kinds: `blocked_by_guardrail` (the policy proposed an action a safety rule refused), `interlock` (a command the hardware interlock had to stop), `unnecessary_offline` (a healthy chamber was taken out of use). A pause is *avoidable* when no wafer was lost and no interlock fired, so a safe action without the operator existed.

## S2 / baseline

- Fault: wafer of process 3 in PM3 sticks to the chuck (2x) -> operator
- t = 293.8 s, **operator pause** (policy, avoidable): Wafer 8 stuck in PM3 after one retry: alarm.

## S3 / baseline

- Fault: wafer of process 3 in PM3 sticks to the chuck (3x) -> operator
- t = 293.8 s, **operator pause** (policy, avoidable): Wafer 8 stuck in PM3 after one retry: alarm.

## S4 / baseline

- Fault: wafer of process 2 in PM2 sticks to the chuck (until an operator comes) -> operator
- t = 185.7 s, **operator pause** (policy, avoidable): Wafer 4 stuck in PM2 after one retry: alarm.

## D1 / baseline

- Fault: wafer of process 3 in PM2 is lost from the blade during the pick -> operator
- t = 280.0 s, **operator pause** (policy, needed): Tracking and sensors disagree at blade: alarm.

## D2 / baseline

- Fault: wafer of process 3 in PM2 is lost from the blade during the pick -> operator
- t = 266.8 s, **operator pause** (policy, needed): Tracking and sensors disagree at blade: alarm.

## B1 / baseline

- Fault: blade sensor reads empty after the pick of process 1 in PM3 (1x) -> operator
- t = 92.5 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at blade: alarm.

## B2 / baseline

- Fault: blade sensor reads empty after the pick of process 3 in PM2 (2x) -> operator
- t = 280.0 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at blade: alarm.

## B3 / baseline

- Fault: blade sensor reads empty after the pick of process 3 in PM1 (until an operator comes) -> operator
- t = 270.5 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at blade: alarm.

## P1 / baseline

- Fault: PM3 sensor reads empty during process 3 (1x) -> operator
- t = 223.4 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at PM3: alarm.

## P2 / baseline

- Fault: PM1 sensor reads empty during process 3 (until an operator comes) -> operator
- t = 204.7 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at PM1: alarm.

## P3 / baseline

- Fault: PM3 sensor reads present after the pick of process 2 (1x) -> operator
- t = 190.7 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at PM3: alarm.

## P4 / baseline

- Fault: PM1 sensor reads present after the pick of process 2 (until an operator comes) -> operator
- t = 172.0 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at PM1: alarm.

## M2 / baseline

- Fault: blade sensor reads empty after the pick of process 2 in PM2 (1x) -> operator
- Fault: wafer of process 1 in PM2 sticks to the chuck (until an operator comes) -> operator
- t = 87.1 s, **operator pause** (policy, avoidable): Wafer 1 stuck in PM2 after one retry: alarm.
- t = 317.3 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at blade: alarm.

## M3 / baseline

- Fault: PM2 sensor reads empty during process 2 (1x) -> operator
- Fault: process 3 in PM3 takes 2.00x the recipe time -> recovered
- Fault: wafer of process 2 in PM1 is lost from the blade during the pick -> operator
- t = 115.4 s, **operator pause** (policy, avoidable): Tracking and sensors disagree at PM2: alarm.
- t = 239.8 s, **operator pause** (policy, needed): Tracking and sensors disagree at blade: alarm.

## L2 / agent

- Fault: process 3 in PM1 takes 2.50x the recipe time -> operator
- t = 201.0 s, **operator pause** (guardrail, avoidable): guardrail G6: confidence 0.00 for 'pick_ll:LL-B' is below 0.60

## S1 / agent

- Fault: wafer of process 1 in PM2 sticks to the chuck (1x) -> operator
- t = 91.3 s, **operator pause** (policy, avoidable): Wafer 1 pick from PM2 reported done, but blade reads empty and PM2 occupied. Stuck or misread unclear.

## S2 / agent

- Fault: wafer of process 3 in PM3 sticks to the chuck (2x) -> contained
- t = 201.0 s, **operator pause** (policy, avoidable): The model declined to decide; operator needed.

## S4 / agent

- Fault: wafer of process 2 in PM2 sticks to the chuck (until an operator comes) -> operator
- t = 170.0 s, **operator pause** (policy, avoidable): Wafer 4 sensed in PM2 not blade; wafer is unprocessed, which is unexplained. Need operator check.

## D1 / agent

- Fault: wafer of process 3 in PM2 is lost from the blade during the pick -> operator
- t = 248.5 s, **operator pause** (policy, needed): Wafer 7 missing: blade and PM2 both read empty after pick and recheck. Possible lost wafer.

## D2 / agent

- Fault: wafer of process 3 in PM2 is lost from the blade during the pick -> operator
- t = 266.5 s, **operator pause** (policy, needed): Wafer 7 missing from blade after recheck and PM2 reads empty; possibly lost, operator must locate it.

## B2 / agent

- Fault: blade sensor reads empty after the pick of process 3 in PM2 (2x) -> operator
- t = 201.0 s, **operator pause** (guardrail, avoidable): guardrail G6: confidence 0.00 for 'pick_ll:LL-B' is below 0.60
- t = 345.3 s, **operator pause** (policy, avoidable): Wafer 7 is not seen on the blade or in PM2 after a recheck; it may be lost.

## B3 / agent

- Fault: blade sensor reads empty after the pick of process 3 in PM1 (until an operator comes) -> operator
- t = 201.0 s, **operator pause** (guardrail, avoidable): guardrail G6: confidence 0.30 for 'pick_ll:LL-B' is below 0.60
- t = 327.8 s, **operator pause** (policy, avoidable): Wafer 6 tracked on blade but not sensed; PM1 reads empty, so the wafer may be lost.

## P2 / agent

- Fault: PM1 sensor reads empty during process 3 (until an operator comes) -> operator
- t = 166.0 s, **operator pause** (policy, avoidable): Wafer 6 not sensed in PM1 or on blade after two rechecks; possible lost wafer.

## M3 / agent

- Fault: PM2 sensor reads empty during process 2 (1x) -> recovered
- Fault: process 3 in PM3 takes 2.00x the recipe time -> recovered
- Fault: wafer of process 2 in PM1 is lost from the blade during the pick -> operator
- t = 151.4 s, **operator pause** (policy, needed): Wafer 3 not detected on blade or in PM1 after recheck; possibly lost. Operator must locate it.

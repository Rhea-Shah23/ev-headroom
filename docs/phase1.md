# Phase 1: what the climate signals contain

Tables are in `docs/phase1/`, rebuilt with `python -m ev_headroom.phase1_report`. All 54 weeks,
27 plug-in cars, 4,109 trips, 682 hours.

## Main points

- Heating in the cold is barely measured. Below 0 C there are 11.8 heater hours from EVs, nearly
  all from two Leafs (cars 10 and 455), and 0.2 hours from PHEVs.
- The AC signal of cars 537 and 545 is wrong. It is battery voltage times a constant 16 A.
- The heater signal of cars 457, 550 and 569 is doubtful. It reads exactly 900 W for 50% to 82% of
  the time it is on, including in hot weather. Car 457 looked normal when only its AC was checked.

## Claims from a separate Claude review

| Claim | Verdict | Evidence |
|---|---|---|
| 537 and 545 have implausible AC power | Correct | Stopped with the engine off, reported AC is more than 500 W above total battery output for 97% (537) and 93% (545) of the time. The highest of the other 25 cars is 0.7%. |
| Hybrid heater data starts around June 2018 | Correct, but incomplete | The first PHEV heater reading is on June 21, 2018. Only 11 of the 24 PHEVs ever report one, and 2 of those 11 only report zero. |
| 541 has under an hour of data | Correct | 0.76 hours in 10 trips, March to May 2018 |
| Trimming removed whole rows | Correct, from indirect evidence | 98% of trips start with the car already moving, at a median of 35 km/h, and every trip's clock starts at 0. Rows are gone and the clock was reset afterwards. Rows are also missing inside trips: 42 gaps over 60 s hold 13 hours. |

The second claim matters more than it sounds: the PHEV heater record misses the whole winter.

## Hours by temperature

Hours with a reading, and the number of cars. `hours.csv` has every car, signal and 5 C bin.

| Signal | Type | below -10 C | -10 to 0 | 0 to 10 | 10 to 20 | 20 to 30 | 30 and up |
|---|---|---|---|---|---|---|---|
| AC | EV | 0.7 (2) | 11.0 (3) | 24.8 (3) | 15.1 (3) | 21.9 (2) | 5.3 (3) |
| AC | PHEV | 14.5 (18) | 77.9 (22) | 195.4 (24) | 110.7 (23) | 170.8 (23) | 34.0 (18) |
| Heater | EV | 0.7 (2) | 11.0 (3) | 24.8 (3) | 15.1 (3) | 21.9 (2) | 5.3 (3) |
| Heater | PHEV | none | 0.2 (2) | 11.1 (8) | 17.3 (10) | 44.4 (11) | 8.9 (8) |

These include the suspect signals above.

## How long one row may count

A row counts until the next row of the same trip, up to a cap. The last row of a trip counts for 0 s.

**Cap: 60 s** (Rhea's decision), because AC and outside temperature update once every 60 s. A reading stands
for at most one update. The cap was compared on 75 percentiles (p50, p95 and p99 of each signal,
vehicle type and 10 C bin):

| Cap | Hours | Percentiles that differ from the 60 s cap | Largest difference |
|---|---|---|---|
| 1 s | 593.0 | 10 of 75 | 250 W |
| 5 s | 661.7 | 6 of 75 | 100 W |
| 10 s | 673.7 | 2 of 75 | 40 W |
| 30 s | 682.1 | 0 of 75 | 0 W |
| 60 s | 682.5 | | |
| 120 s | 683.1 | 0 of 75 | 0 W |
| None | 694.7 | 7 of 75 | 100 W |

Any cap from 30 s to 120 s gives the same answer.

## Three rules for flagging a bad signal

Rhea chose rule A for AC, with cars that have too little stopped time marked "not testable". Phase 2
applies it. The evidence for every car is in `rule_evidence.csv`.
"Probably wrong" is a judgement, since VED has no reference measurement.

| Rule | AC signals flagged | Heater signals flagged | Probably wrong flags | What it misses |
|---|---|---|---|---|
| **A. More than the battery.** Over 500 W above total battery output for more than half of the time spent stopped with the engine off. | 537, 545 | none | none | Small errors: the 900 W heater readings fit inside the margin. Car 9 has no stopped time with a heater reading, and cars 9 and 379 have under 2 minutes for AC. |
| **B. Never off.** On for more than 95% of the time. | 537, 545, 497 | 550 | 497: 2.8 hours in November 2017, and its AC varies and stays below battery output | 457 and 569, which are off some of the time |
| **C. Wrong season.** On for more than half of the time when it should be off: AC below 0 C, heater at 20 C and above. | 537, 545, 10, 455 | 457, 550 | 10 and 455: the two main Leafs. Both run AC in the cold, which could be defrosting or a heat pump. | 569, at 42%. Cars with no driving in the off season: 9 and 497 for AC. |

How firm each threshold is:

- A: any cut-off from 1% to 93% flags the same two AC signals. For the heater, the highest is 569 at 14%.
- B: the next car after 497 is 455, on for 69% of the time.
- C: Leaf 10 is at 55% and Leaf 455 at 58%, so a cut-off of 60% would clear both.

A is the only rule based on physics. B and C describe what normal use looks like.

## Not done

- `notebooks/01_ingest_databricks.py` has been run on Databricks for four weeks only (180103, 180110,
  180704, 180711). Rhea's run gave 47.51 hours, 0 NaN and 199,018 rows with no heater reading. The
  same weeks give the same numbers locally. The run on all 54 weeks is still to do.
- The hand calculation of one short trip is Rhea's.

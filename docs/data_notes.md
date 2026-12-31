# Data notes

What VED actually contains, checked against the files. "Paper" means arXiv 1905.02081.
Version used: commit `6baa496` of https://github.com/gsoh/VED.

## Checked in Phase 0

| Question | Answer | How checked |
|---|---|---|
| How is the dynamic data packaged? | Two archives, `Part1` and `Part2`, holding 54 weekly CSVs | Listed and extracted both |
| What does the filename date mean? | `yymmdd`: `VED_171101_week.csv` is the week of Nov 1, 2017. The VED README says `mmddyy`. | Listed all filenames |
| Exact column headers? | 22 columns, identical in all 54 files, listed in `src/ev_headroom/schema.py` | Compared every header line with the schema |
| How are missing values encoded? | As `NaN`. There are no empty fields. | Scanned every field in all 54 files |
| Do headers match the VED README? | No. The files say `OAT[DegC]`, the README says `Outside Air Temperature[DegC]`. | Read both |

## Checked in Phase 1

Numbers are in `docs/phase1/` unless marked as a one-off check.

| Question | Answer |
|---|---|
| Does `Timestamp` restart for each trip? | Yes, at 0 in all 4,109 plug-in trips |
| Which vehicles report AC in kW, which in W, any both? | 12 PHEVs in kW. 12 PHEVs and all 3 EVs in W. None report both. Table II of the paper says EVs report kW, which does not match the files. |
| How many PHEVs have usable heater data? | 11 report a value, from June 21, 2018 on. 2 of them (9 and 567) only report zero, and others are doubtful: see `phase1.md`. |
| Real update interval per signal? | Median time between changes: 60 s for AC and outside temperature, 74 s for the heater. One-off check: 60 s for SOC, 5 s for voltage, 1 s for current and speed. |
| Are rows already forward-filled? | Yes. Rows are 0.6 s apart (median) and AC changes about once a minute, yet no trip has AC or heater values on only some of its rows. This is why the project does not fill anything itself. |
| Were trimmed sections deleted as whole rows? | Yes, as far as the data can show. See `phase1.md`. One-off check: no plug-in row lacks coordinates. |
| Sign of battery current? | Negative is discharging, as the paper says. EVs above 60 km/h show a median of 10.4 kW leaving the battery. |

Still open: what the paper's 19.4% heater coverage for PHEVs counts. It matches neither cars
(11 of 24) nor hours (82 of 603).

## Affects what the results can claim

- The paper (Section III) removes data outside a rectangle around Ann Arbor and keeps only the part
  of each trip between its first and last major intersections. This goes beyond trimming the start
  and end: some highway driving is missing and trips look shorter than they were.
- The paper lists 4,721 miles for the 3 EVs and 45,470 miles for the 24 PHEVs (Table I). It does
  not give driving hours. The files hold 78.9 hours for the EVs and 603.6 for the PHEVs.

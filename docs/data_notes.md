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

## Open, to be answered from the data in Phase 1

| Question | What the paper or README says |
|---|---|
| Does `Timestamp` restart for each trip? | Not stated |
| Which vehicles report AC in kW, which in W, any both? | Table II: PHEVs 50% kW and 50% W, EVs 100% kW |
| How many PHEVs have usable heater data? | Table II: 19.4% populated for PHEVs, 100% for EVs. 19.4% of 24 is 4.7, so it is probably not a plain count of vehicles. |
| Real sampling interval per signal? | Table II: 60 s for AC, heater, outside temperature and SOC. 5 s for voltage. 1 s for current and speed. |
| Are rows already forward-filled? | Not stated |
| Were trimmed sections deleted as whole rows, or only their GPS coordinates? | Unclear. Section III mostly describes GPS trajectories. If only coordinates were removed, warm-up data may survive. |
| Sign of battery current? | Section II.B: positive is charging, negative is discharging |

## Affects what the results can claim

- The paper (Section III) removes data outside a rectangle around Ann Arbor and keeps only the part
  of each trip between its first and last major intersections. This goes beyond trimming the start
  and end: some highway driving is missing and trips look shorter than they were.
- The paper lists 4,721 miles for the 3 EVs and 45,470 miles for the 24 PHEVs (Table I). It does
  not give driving hours. Phase 1 counts them.

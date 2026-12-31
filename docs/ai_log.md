# AI use log

Real events only. The third column says who did the checking.

## Phase 0, 2026-12-31 (Claude Code)

| Task | What AI produced | How it was checked | What was wrong or changed |
|---|---|---|---|
| Read the VED paper | Summary of vehicle counts, sampling times and heater coverage | Claude rendered page 3 of the PDF and read Table II directly | The first summary could not match Table II percentages to rows. The figures in `data_notes.md` come from the page itself. |
| Find the data files | Download steps with checksums | Claude ran them and compared the results with the VED file listing | The brief expected one archive and `mmddyy` filenames. There are two archives and the dates are `yymmdd`. |
| List column names | `src/ev_headroom/schema.py` | Claude compared it with the header line of all 54 files | The VED README's temperature column name does not match the files |
| Write tests | Hand-made fixture and 4 tests | Claude ran them locally | The fixture was generated from the schema, so the header test alone could not prove the schema was right. The comparison with all 54 files was added for that reason. |
| Name the header test | `test_header_matches_ved_files` | Rhea reviewed it | The name claimed too much: the test only compares the fixture with our schema. Rhea had it renamed to `test_fixture_header_matches_schema`. |
| Encode missing values in the fixture | Empty fields, a guess labeled as unchecked | Rhea asked for `NaN`. Claude then scanned all 54 files. | The guess was wrong. VED uses `NaN` and has no empty fields. |
| Comment in `schema.py` | A claim that trip numbers repeat across vehicles | Not checked | Removed, because nobody had verified it |

## Before Phase 1, 2026-12-31: car 537's AC signal

Rhea flagged car 537 and supplied `plot_537.py`. Claude ran it, did the battery check and wrote this
entry.

Car 537 reports 5.3 to 6.4 kW of AC power at every outside temperature from -17 to 33.5 C and never
reads zero, while car 457 reads zero in half of its rows and climbs with heat above about 20 C.
That cannot be right: when 537 is stopped with its engine off, the reported AC (median 6.0 kW) is
more than the whole battery is supplying (median 0.75 kW) in 97% of rows, against 0.5% for car 457.
The reading is almost exactly battery voltage times a constant 16 A, so it follows the battery and
not the cabin; the cause is unknown.

Shares and medians count rows, not time. The battery check was a one-off and is not in
`plot_537.py`.

## Phase 1, 2026-12-31 (Claude Code)

Rhea passed on four claims from a separate Claude review: 537 and 545 have implausible AC power,
hybrid heater data starts around June 2018, 541 has under an hour of data, and trimming removed
whole rows. Claude Code did not see that review, only the claims, and tested each one against the
files. All four hold. The evidence and two caveats are in `phase1.md`. Both reviewers are Claude, so
their agreement is not independent proof. The tables are.

| Task | What AI produced | How it was checked | What was wrong or changed |
|---|---|---|---|
| Convert NaN to null | Loader and a test | Claude removed the conversion to see if the test failed | It still passed. The test itself turned NaN into null. Claude rewrote it to read the stored values, and it now fails without the conversion. |
| Other tests | 17 more tests | Claude broke the code in five other ways: units, trip boundaries, cap, time weighting, engine-off filter | Each break failed one test |
| Check the heater signals | Evidence for every car, not just the ones in the claims | Claude compared temperature, battery output and repeated values | Found a constant 900 W in cars 457, 550 and 569, which the claims did not mention. Earlier work had used 457 as the normal car, based on AC only. |
| Rule for bad signals | Three options | Run on every car | Claude had recommended the battery rule before Phase 1. It misses the 900 W heater readings. |
| Databricks notebook | `01_ingest_databricks.py` | Python run locally with a stand-in for Spark | Not run on Databricks |

## Phase 2, 2026-12-31 (Claude Code)

Rhea chose rule A, the 60 s cap, the "not testable" status and the two-Leaf heating case study, and ran
the ingest notebook on Databricks for four weeks.

Rhea also passed on a fifth claim from a separate Claude review: at 30 C and up, flagged cars raise
PHEV p99 from about 3,680 W to 6,080 W. It is correct. The SQL and the Python functions both give
3,680 W and 6,080 W on all 54 weeks.

| Task | What AI produced | How it was checked | What was wrong or changed |
|---|---|---|---|
| SQL notebook | `02_ac_demand.sql` | Claude ran the file itself in Spark on 54 weeks and on Rhea's four, and compared every value with Python | All values matched |
| Test of the notebook | 5 tests on made-up cars | Claude broke the SQL in six ways | Each break failed at least one test |
| Rule A on four weeks | Status of each car | Compared with the 54-week run | Car 545 has 1.2 stopped minutes in the four weeks, so it is "not testable" there and stays in the "without flagged" rows. It is flagged on 54 weeks. |
| 900 W heater check | The comparison Rhea asked for, plus readings of 0 W and above 900 W | Computed in SQL and Python | Comparing with 900 W alone could not show whether the method detects real heating. The extra rows do. |

## Phase 3, 2026-12-31 (Claude Code)

Rhea chose the minimum of 5 cars and 10 hours for a p99, the two-Leaf case study for EV p50 and p95, and
keeping untestable cars in with a label.

Rhea passed on two more claims from a separate Claude review: a 95% range of about 2,960 to 4,680 W for
hot-weather PHEV p99, and 3,280 W without cars 457 and 569. Both hold. Claude Code got 2,920 to 4,680 W
and 3,280 W.

| Task | What AI produced | How it was checked | What was wrong or changed |
|---|---|---|---|
| Bootstrap by car | `phase3_report.py` | Claude computed the range a second way in a separate script | Both gave the same range |
| Phase 2 finding | "Cars 537 and 545 raise PHEV p99 at 30 C and up" | Claude listed the hours of each car in that range | Wrong. Car 545 has no driving that hot, so 537 alone does it. `phase2.md` is corrected. The description of PR #4 still has the mistake. |
| Minimum for a p99 | The rule in SQL and Python, with tests | Claude reviewed the made-up data | The made-up EV had under 10 hours, so no test covered the 5-car limit by itself. Claude gave it more hours. |
| Tests | 9 more tests | Claude broke the code and SQL in 11 ways | Each break failed at least one test |
| Headline chart | `headline.png` | Claude looked at the image | The first version printed "18.0 cars" and "6,080.0 W" |
| Dashboard query | `ac_demand_dashboard.sql` | Compared with Python on 54 weeks. Rhea later ran it on Databricks. | Same results |
| Advice in the README | "Collect more cars, not more hours", because "most of the uncertainty comes from differences between cars" | Rhea reviewed it | Not supported. The time at or above p99 comes from only a few trips, so more hot-weather trips would help too. Rhea had it changed. |
| Minutes at or above p99 | "14.7 of the 19.7 minutes" in `phase3.md` | Claude added up `top_cars.csv` | The total is 20.2. Corrected. |

Rhea ran the PR #4 notebooks on Databricks on all 54 weeks: 682.18 hours, cars 537 and 545 flagged, and a
PHEV p99 at 30 C and up of 6,080 W for all cars and 3,680 W without flagged cars. The local results are the
same. After PR #5, Rhea also ran the changed notebook and the dashboard query there on all 54 weeks, with
the same results.

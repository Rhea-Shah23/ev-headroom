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

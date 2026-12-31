# AI use log

Real events only. "Checked by" says who did the checking. Rhea's review happens in the pull request
and is not claimed here.

## Phase 0, 2026-12-31 (Claude Code)

| Task | What AI produced | How it was checked | What was wrong or changed |
|---|---|---|---|
| Read the VED paper | Summary of vehicle counts, sampling times and heater coverage | Claude rendered page 3 of the PDF and read Table II directly | The first summary could not match Table II percentages to rows. The figures in `data_notes.md` come from the page itself. |
| Find the data files | Download steps with checksums | Claude ran them and compared the results with the VED file listing | The brief expected one archive and `mmddyy` filenames. There are two archives and the dates are `yymmdd`. |
| List column names | `src/ev_headroom/schema.py` | Claude compared it with the header line of all 54 files | The VED README's temperature column name does not match the files |
| Write tests | Hand-made fixture and 4 tests | Claude ran them locally | The fixture was generated from the schema, so the header test alone could not prove the schema was right. The comparison with all 54 files was added for that reason. |
| Comment in `schema.py` | A claim that trip numbers repeat across vehicles | Not checked | Removed, because nobody had verified it |

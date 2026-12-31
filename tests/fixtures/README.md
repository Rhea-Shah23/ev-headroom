# Test data, not VED

`handmade_trips_not_ved.csv` was made up to test code. None of its values are measurements, and
nothing in it may appear in a result. It uses the real VED header so the code sees the same columns.

Vehicle IDs start at 9001. The highest real `VehId` is 630, so the two cannot be confused.

| VehId | Trip | What it is for |
|---|---|---|
| 9001 | 1 | AC reported in kW (1.2) |
| 9002 | 1 | Same trip with AC reported in W (1200). Must give the same result as 9001. |
| 9003 | 1 | Uneven gaps between rows (60 s, then 180 s), so rows count for different lengths of time |
| 9003 | 2 | First heater value is missing: it must stay missing, and trip 1's 1000 W must not carry in. The 20 minute gap before the last row tests the cap on how long one row counts. |

The Phase 2 SQL test makes its own cars, also numbered from 9001, inside the test file.

Missing values are written as `NaN`, as they are in the VED files, and become null on load. Nothing
is filled in.

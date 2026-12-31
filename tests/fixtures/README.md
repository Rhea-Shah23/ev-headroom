# Test data, not VED

`handmade_trips_not_ved.csv` was made up to test code. None of its values are measurements, and
nothing in it may appear in a result. It uses the real VED header so the code sees the same columns.

Vehicle IDs start at 9001. The highest real `VehId` is 630, so the two cannot be confused.

| VehId | Trip | What it is for |
|---|---|---|
| 9001 | 1 | AC reported in kW (1.2) |
| 9002 | 1 | Same trip with AC reported in W (1200). Must give the same result as 9001. |
| 9003 | 1 | Uneven gaps between rows (60 s, then 180 s), so weighting by time and by row differ |
| 9003 | 2 | First heater value is missing: trip 1's 1000 W must not carry in. Later, a 20 minute gap tests the fill limit. |

Missing values are empty fields here. How VED encodes them is checked in Phase 1, and this file
will change if it differs.

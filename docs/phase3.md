# Phase 3: how far can the p99 be trusted?

PHEV AC power at 30 °C and up. Everything here comes from `python -m ev_headroom.phase3_report`, which
saves to `docs/phase3/`, unless marked as a one-off check.

## Decisions (Rhea)

- p99 is shown only with at least 5 cars and 10 hours.
- EVs keep p50 and p95, as a case study of two Leafs.
- Cars that are not testable stay in, labeled. Neither of them was driven at 30 °C or above, so they do
  not affect this page.

## Results

| Cars used | Cars | Hours | p99 | 95% range |
|---|---|---|---|---|
| All cars | 18 | 34.1 | 6,080 W | 3,280 to 6,160 W |
| Without flagged | 17 | 33.2 | 3,680 W | 2,920 to 4,680 W |
| Without flagged, 457 or 569 | 15 | 26.7 | 3,280 W | 2,600 to 3,640 W |

- **Only car 537 matters here.** Car 545 is flagged too, but has no driving at 30 °C or above.
- **Two cars hold up the p99.** Cars 457 and 569 supply 14.7 of the 20.2 minutes at or above it. The code
  finds them by that measure, not by ID. Leaving out either one alone moves p99 by 160 W at most.
  Leaving out both moves it by 400 W.
- **That time comes from few trips.** Only 12 of the 259 trips at 30 °C and up reach the p99, and 6 of
  those are by cars 457 and 569 (one-off check).
- **That does not make their readings wrong.** Both pass rule A. They may just use more AC.

## How the range is made

1. Draw 17 cars from the 17, with replacement. Some appear twice and some not at all.
2. Pool all the driving of the drawn cars and take the time-weighted p99.
3. Repeat 10,000 times with seed 0. The range runs from the 2.5th to the 97.5th percentile.

Whole cars are drawn because the rows of one car are alike. Drawing rows instead gives 3,640 to 3,720 W
(one-off check, 200 repeats), which is far too confident.

## How to read it

- **It is rough.** Seventeen cars are few, and a range like this tends to be too narrow with few cars. It
  can only reuse cars that are in the data.
- **The two ranges overlap, but that is not doubt about car 537.** 36% of the draws from all 18 cars miss
  537, and none of those is above 4,760 W. Every draw that includes it is at least 5,960 W (one-off check).
- **The lower end moves a little with the seed.** Seeds 0, 1 and 2 give 2,920, 3,000 and 2,960 W. The upper
  end is 4,680 W each time (one-off check).

## Claims from a separate Claude review

| Claim | Result |
|---|---|
| 95% range of about 2,960 to 4,680 W | Holds. 2,920 to 4,680 W here, and the 40 W is within the change between seeds. |
| 3,280 W without 457 and 569 | Correct |

## The dashboard query

`sql/ac_demand_dashboard.sql` returns one row for each vehicle type, temperature range and choice of cars.
It is a single query, because views made in the notebook are temporary. The three filters are ordinary
columns.

## How it was checked

- The range was computed twice with separately written code, with the same result.
- The dashboard query matches the Python functions on all 96 values for 54 weeks.
- The code and SQL were broken on purpose in 11 ways, and a test failed each time.
- Rhea ran the notebook as changed in Phase 3 and the dashboard query on Databricks, on all 54 weeks, with
  the same results. The ranges have only been computed locally.
- Both the code and its checks were written by Claude, so a shared misunderstanding would not show up.

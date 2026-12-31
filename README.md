# ev-headroom

Can the climate power signals in the Vehicle Energy Dataset be trusted for sizing hardware?

**Not without checking them first. One car's impossible AC signal raises the hot-weather p99 of plug-in
hybrids from 3,680 W to 6,080 W. With it removed, 17 cars narrow the p99 only to about 2,900 to 4,700 W.**

![AC power p99 for plug-in hybrids at 30 °C and up. Every car: 6,080 W, range 3,280 to 6,160 W. With the impossible signal removed: 3,680 W, range 2,920 to 4,680 W.](docs/phase3/headline.png)

p99 is the AC power that 99% of driving time stays at or below. The bad signal has 2% of the hours, but
it reads about 6 kW all the time. While that car is stopped with its engine off, its reported AC is more
than 500 W above everything the battery supplies, 97% of the time.

## The dashboard

Built in Databricks from [`sql/ac_demand_dashboard.sql`](sql/ac_demand_dashboard.sql), with filters for flagged
cars, vehicle type and temperature. Both views show plug-in hybrids on the same scale.

**Every car:** AC demand looks the same in freezing weather as in extreme heat, which makes no sense.

![Databricks dashboard with every car. p99 AC power is 6,160 W below 0 °C, 6,120 W from 0 to 20 °C, 6,200 W from 20 to 30 °C and 6,080 W at 30 °C and up.](docs/dashboard/all_cars.png)

**Without flagged cars:** demand rises with temperature, as it should.

![The same dashboard without flagged cars. p99 AC power is 100 W below 0 °C, 520 W from 0 to 20 °C, 1,500 W from 20 to 30 °C and 3,680 W at 30 °C and up.](docs/dashboard/without_flagged.png)

## What an engineer should do

- **Check climate power against battery output first.** A load cannot draw more than its source
  supplies. This check flagged two of the 25 cars it could test, without using car IDs.
- **Use the range, not 3,680 W.** Two of the 17 cars supply 15 of the 20 minutes at or above p99.
  Without them it is 3,280 W.
- **Do not size fuses or connectors from this.** The data shows sustained load, not peaks.
- **Do not size heaters from it either.** Three hybrids report exactly 900 W of heating that does not
  show up in the battery.
- **Collect more cars and more hot-weather trips.** The time at or above p99 comes from only a few trips.

## Limits

- 27 plug-in vehicles: 24 hybrids (PHEVs) and 3 EVs, all driven in Ann Arbor, Michigan.
- The EVs are all 2013 Nissan Leafs, and almost all of their hours come from two. They are a case study
  with p50 and p95 only.
- p99 is shown only with at least 5 cars and 10 hours.
- With 17 cars the range is itself rough. It cannot include a kind of car that is not in the data.
- Climate power is sampled about once a minute, so short peaks are invisible.
- Trip starts and ends were removed for privacy, so warm-up demand is probably understated.
- PHEV heater readings begin in June 2018, so they miss the winter. The engine can also heat the cabin.
- Two PHEVs have too little stopped time to test. They stay in and are labeled. Neither was driven at
  30 °C or above.

## How to run

Needs Python 3.12 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,plot]"
ruff check . && ruff format --check . && pytest
```

[Download VED](docs/download.md), then:

```bash
python -m ev_headroom.phase3_report   # the chart, ranges and top cars
pip install -e ".[spark]"             # the SQL also needs Java 17 or newer
python -m ev_headroom.phase2_check    # runs the SQL and checks it against Python
```

On Databricks, run `notebooks/01_ingest_databricks.py`, then `notebooks/02_ac_demand.sql`.
`sql/ac_demand_dashboard.sql` is the dashboard query.

Both notebooks and the dashboard query have been run on Databricks on all 54 weeks, with the same results
as the local run. The ranges are computed only in Python on a laptop.

## More

- Details: [signal checks](docs/phase1.md), [AC demand](docs/phase2.md), [uncertainty](docs/phase3.md),
  [data notes](docs/data_notes.md)
- Claude Code helped write this project. [The AI log](docs/ai_log.md) records what it produced, how that
  was checked and what was wrong.
- Data: [Vehicle Energy Dataset](https://github.com/gsoh/VED), Apache 2.0. G. Oh, D. J. LeBlanc, H. Peng,
  arXiv:1905.02081. It is not included here.
- Code: [Apache 2.0](LICENSE)

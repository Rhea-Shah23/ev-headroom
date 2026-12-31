# ev-headroom

Can the climate power signals in the Vehicle Energy Dataset be trusted for sizing hardware?

**Status:** the signals have been loaded and checked ([docs/phase1.md](docs/phase1.md)). Climate
power results are still being reviewed and are not reported here yet.

## Data

[Vehicle Energy Dataset (VED)](https://github.com/gsoh/VED), Apache 2.0. Real driving in Ann Arbor,
Michigan, from November 2017 to November 2018.

> G. Oh, D. J. LeBlanc, H. Peng. Vehicle Energy Dataset (VED), A Large-scale Dataset for Vehicle
> Energy Consumption Research. arXiv:1905.02081.

Raw data is not in this repository. [docs/download.md](docs/download.md) has the steps, and
[docs/data_notes.md](docs/data_notes.md) records what has been checked and what is still open.

## Limits

- Only 27 plug-in vehicles: 24 PHEVs and 3 EVs. All 3 EVs are 2013 Nissan Leafs.
- Climate power is sampled about once a minute, so short transients are invisible. Results will
  describe sustained load, not fuse or connector peak ratings.
- Trip starts and ends were removed for privacy, so warm-up demand is probably understated.
- PHEV heater readings begin in June 2018, so they miss the winter.
- All driving is in Ann Arbor, Michigan. The paper says data outside a rectangle
  around the city was removed.
- A PHEV engine can supply cabin heat, so PHEVs and EVs are always shown separately.

## Run the checks

Needs Python 3.12 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && pytest
```

With VED downloaded, `python -m ev_headroom.phase1_report` rebuilds the tables in `docs/phase1/`.

## How AI was used

Claude Code helped write this project. [docs/ai_log.md](docs/ai_log.md) records what it produced,
how that was checked, and what was wrong.

## License

The code is under [Apache 2.0](LICENSE). VED is a separate work with its own Apache 2.0 license.

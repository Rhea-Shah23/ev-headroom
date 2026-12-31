"""Read VED files. Values are renamed and typed here, never changed."""

from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import pandas as pd

from ev_headroom.schema import DAY_NUM, ENGINE_RPM, SIGNALS, TIMESTAMP_MS, TRIP_KEY

# CSV column -> the name used from here on. Databricks table columns cannot contain the
# spaces and brackets that VED uses.
RENAME = {
    TRIP_KEY[0]: "veh_id",
    TRIP_KEY[1]: "trip",
    DAY_NUM: "day_num",
    TIMESTAMP_MS: "timestamp_ms",
    ENGINE_RPM: "engine_rpm",
    **{column: name for name, column in SIGNALS.items()},
}


def read_plug_in_types(static_xlsx):
    """Return {VehId: "EV" or "PHEV"} from the static file, so no car ID is typed by hand."""
    static = pd.read_excel(static_xlsx)
    return dict(zip(static["VehId"], static["EngineType"], strict=True))


def read_week(csv_path, veh_ids):
    """Read one weekly file. Return the rows of the given cars and the number of rows read.

    The pyarrow types have a real null. VED writes missing values as "NaN", and a NaN that
    survives into Spark sorts above every number, which would corrupt any high percentile.
    """
    week = pd.read_csv(
        csv_path, usecols=list(RENAME), na_values=["NaN"], dtype_backend="pyarrow"
    ).rename(columns=RENAME)
    return week[week["veh_id"].isin(list(veh_ids))], len(week)


def read_weeks(folder, veh_ids, workers=1, weeks=None):
    """Read the weekly files in a folder. Return all rows of the given cars and rows read.

    weeks limits it to some files, named like "180103". The default is every file.
    """
    paths = sorted(Path(folder).rglob("VED_*_week.csv"))
    if weeks is not None:
        paths = [path for path in paths if path.name.split("_")[1] in weeks]
    if not paths:
        raise FileNotFoundError(f"No VED weekly files in {folder}")
    read = partial(read_week, veh_ids=list(veh_ids))
    if workers == 1:
        weeks = [read(path) for path in paths]
    else:
        with ProcessPoolExecutor(workers) as pool:
            weeks = list(pool.map(read, paths))
    return pd.concat([rows for rows, _ in weeks], ignore_index=True), sum(n for _, n in weeks)

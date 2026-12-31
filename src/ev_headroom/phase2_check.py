"""Run notebooks/02_ac_demand.sql in local Spark and check every number against Python.

Usage: python -m ev_headroom.phase2_check [--weeks 180103 180110 ...]
Needs Java 17 or newer and `pip install -e ".[spark]"`. Without --weeks it uses all 54 weeks and
saves the tables to docs/phase2/.
"""

import argparse
from pathlib import Path

import pandas as pd

from ev_headroom.checks import rule_evidence, share_of_time, weighted_percentile
from ev_headroom.clean import add_seconds, drop_bad_rows, to_watts
from ev_headroom.load import read_plug_in_types, read_weeks

NOTEBOOK = Path("notebooks/02_ac_demand.sql")
TABLE = "workspace.default.ved_clean"
RESULTS = ["car_status", "ac_demand", "leave_one_out", "heater_900"]
KEYS = {
    "car_status": ["veh_id"],
    "ac_demand": ["vehicle_type", "temp_range", "cars_used"],
    "leave_one_out": ["left_out"],
    "heater_900": ["veh_id", "heater_reading"],
}
TEMP_RANGES = {
    "1: below 0 C": (-100, 0),
    "2: 0 to 20 C": (0, 20),
    "3: 20 to 30 C": (20, 30),
    "4: 30 C and up": (30, 100),
}


def start_spark():
    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.master("local[4]")
        .config("spark.driver.memory", "4g")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def run_notebook(spark, clean_parquet):
    """Run the SQL cells in order. Return the tables they show, by name."""
    spark.read.parquet(str(clean_parquet)).createOrReplaceTempView("ved_clean")
    source = NOTEBOOK.read_text()
    assert source.count(f"FROM {TABLE}") == 1
    shown = []
    for cell in source.replace(f"FROM {TABLE}", "FROM ved_clean").split("-- COMMAND ----------"):
        if "-- MAGIC" in cell:
            continue
        result = spark.sql(cell)
        if result.columns:
            shown.append(
                pd.DataFrame([row.asDict() for row in result.collect()], columns=result.columns)
            )
    return dict(zip(RESULTS, shown, strict=True))


def python_results(clean):
    """The same four tables, computed with the Python functions instead of SQL."""
    clean = clean[clean["ac_w"].notna() & (clean["seconds"] > 0)]
    status = []
    for veh_id, car in clean.groupby("veh_id"):
        found = rule_evidence(car, "ac_w", lambda temp: temp < 0)
        minutes, share = found["stopped_hours"] * 60, found["above_battery_share"]
        verdict = "not testable" if minutes < 2 else "flagged" if share > 0.5 else "passed"
        status.append(
            {
                "veh_id": veh_id,
                "vehicle_type": car["vehicle_type"].iloc[0],
                "status": verdict,
                "hours": found["hours"],
                "tested_minutes": minutes,
                "above_battery_pct": 100 * share,
            }
        )
    status = pd.DataFrame(status)
    flagged = status.loc[status["status"] == "flagged", "veh_id"].tolist()
    good = clean[~clean["veh_id"].isin(flagged)]

    demand = []
    for cars_used, rows in {"all cars": clean, "without flagged": good}.items():
        for temp_range, (low, high) in TEMP_RANGES.items():
            here = rows[(rows["outside_temp_c"] >= low) & (rows["outside_temp_c"] < high)]
            for kind, group in here.groupby("vehicle_type"):
                demand.append(
                    {
                        "vehicle_type": kind,
                        "temp_range": temp_range,
                        "cars_used": cars_used,
                        "cars": group["veh_id"].nunique(),
                        "hours": group["seconds"].sum() / 3600,
                        "p50_w": weighted_percentile(group["ac_w"], group["seconds"], 0.50),
                        "p95_w": weighted_percentile(group["ac_w"], group["seconds"], 0.95),
                        "p99_w": weighted_percentile(group["ac_w"], group["seconds"], 0.99),
                    }
                )

    hot = good[(good["vehicle_type"] == "PHEV") & (good["outside_temp_c"] >= 30)]
    base = weighted_percentile(hot["ac_w"], hot["seconds"], 0.99)
    left_out = []
    for veh_id in [None, *hot["veh_id"].unique()]:
        rest = hot if veh_id is None else hot[hot["veh_id"] != veh_id]
        p99 = weighted_percentile(rest["ac_w"], rest["seconds"], 0.99)
        left_out.append(
            {
                "left_out": "none" if veh_id is None else str(veh_id),
                "hours_removed": (hot["seconds"].sum() - rest["seconds"].sum()) / 3600,
                "hours_left": rest["seconds"].sum() / 3600,
                "p99_w": p99,
                "change_w": p99 - base,
            }
        )

    parked = good[
        (good["speed_kmh"] == 0)
        & (good["engine_rpm"].fillna(0) == 0)
        & good["battery_out_w"].notna()
        & good["heater_w"].notna()
    ]
    heater = []
    for veh_id, car in parked.groupby("veh_id"):
        value = car["heater_w"]
        groups = {
            "0 W": value == 0,
            "900 W exactly": value == 900,
            "above 900 W": value > 900,
            "between 0 and 900 W": (value > 0) & (value < 900),
        }
        if not groups["900 W exactly"].any():
            continue
        for reading, chosen in groups.items():
            group = car[chosen]
            if len(group):
                left = group["battery_out_w"] - group["ac_w"]
                heater.append(
                    {
                        "veh_id": veh_id,
                        "heater_reading": reading,
                        "minutes": group["seconds"].sum() / 60,
                        "median_left_w": weighted_percentile(left, group["seconds"], 0.5),
                        "under_900_pct": 100 * share_of_time(left < 900, group["seconds"]),
                    }
                )
    tables = [status, pd.DataFrame(demand), pd.DataFrame(left_out), pd.DataFrame(heater)]
    return dict(zip(RESULTS, tables, strict=True))


def compare(from_sql, from_python):
    """Raise if any table differs by more than the SQL's rounding. Return numbers compared."""
    compared = {}
    for name, keys in KEYS.items():
        sql, python = from_sql[name], from_python[name]
        if sql.empty and python.empty:
            compared[name] = 0
            continue
        sql, python = (t.set_index(keys).sort_index() for t in (sql, python))
        python = python[sql.columns]
        # Watts are rounded to 1 W and the rest to at least 0.1. Changes combine two roundings.
        tolerance = {
            c: 1.01 if c == "change_w" else 0.51 if c.endswith("_w") else 0.051 for c in sql
        }
        for column in sql:
            if pd.api.types.is_numeric_dtype(python[column]):
                pd.testing.assert_series_equal(
                    sql[column].astype(float),
                    python[column].astype(float),
                    rtol=0,
                    atol=tolerance[column],
                )
            else:
                assert sql[column].tolist() == python[column].tolist(), (name, column)
        compared[name] = sql.size
    return compared


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--weeks", nargs="+", help="for example 180103. Default: all")
    weeks = parser.parse_args().weeks

    raw_folder = Path("data/raw")
    types = read_plug_in_types(raw_folder / "archives" / "VED_Static_Data_PHEV_EV.xlsx")
    raw, _ = read_weeks(raw_folder / "dynamic", types, workers=4, weeks=weeks)
    clean, _ = drop_bad_rows(add_seconds(to_watts(raw)))
    clean = clean.assign(vehicle_type=clean["veh_id"].map(types).astype(str))
    parquet = Path("data") / "phase2_check.parquet"
    clean.to_parquet(parquet, index=False)

    from_sql = run_notebook(start_spark(), parquet)
    compared = compare(from_sql, python_results(clean))
    for name, table in from_sql.items():
        print(f"\n{name}: {compared[name]} values match Python")
        print(table.to_string(index=False))
        if weeks is None:
            Path("docs/phase2").mkdir(parents=True, exist_ok=True)
            table.to_csv(f"docs/phase2/{name}.csv", index=False)


if __name__ == "__main__":
    main()

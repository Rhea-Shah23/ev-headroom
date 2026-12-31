"""Run the Phase 2 SQL notebook in Spark on made-up cars and compare it with Python."""

import os
import shutil

import numpy as np
import pandas as pd
import pytest

from ev_headroom.phase2_check import compare, python_results, run_notebook, start_spark

if "CI" not in os.environ:  # CI must run these tests, never skip them
    pytest.importorskip("pyspark")
    if not (os.environ.get("JAVA_HOME") or shutil.which("java")):
        pytest.skip("needs Java", allow_module_level=True)


def made_up_car(veh_id, kind, ac_w, rows=400, stopped=0.5, heater_w=None, seed=0):
    random = np.random.default_rng(veh_id + seed)
    return pd.DataFrame(
        {
            "veh_id": veh_id,
            "vehicle_type": kind,
            "ac_w": random.choice(ac_w, rows).astype(float),
            "heater_w": float("nan") if heater_w is None else random.choice(heater_w, rows),
            "battery_out_w": random.uniform(400, 2500, rows),
            "outside_temp_c": random.choice([-5.0, -0.5, 0.0, 19.5, 20.0, 29.5, 30.0, 35.0], rows),
            "speed_kmh": np.where(random.random(rows) < stopped, 0.0, 40.0),
            "engine_rpm": float("nan") if kind == "EV" else random.choice([0.0, 1200.0], rows),
            "seconds": random.choice([0.0, 0.6, 1.0, 5.0, 60.0], rows),
        }
    )


@pytest.fixture(scope="module")
def tables(tmp_path_factory):
    cars = [
        made_up_car(9001, "PHEV", [0, 300, 800, 2000]),
        made_up_car(9002, "PHEV", [0, 400], heater_w=[0.0, 900.0, 2000.0, 500.0]),
        made_up_car(9003, "PHEV", [5900, 6100], heater_w=[0.0, 900.0]),
        made_up_car(9004, "PHEV", [0, 300], stopped=0.0),
        made_up_car(9005, "EV", [0, 250, 1100]),
    ]
    clean = pd.concat(cars, ignore_index=True).convert_dtypes(dtype_backend="pyarrow")
    path = tmp_path_factory.mktemp("spark") / "clean.parquet"
    clean.to_parquet(path, index=False)
    spark = start_spark()
    yield run_notebook(spark, path), python_results(clean)
    spark.stop()


def test_sql_matches_python(tables):
    assert all(count > 0 for count in compare(*tables).values())


def test_each_car_gets_the_expected_status(tables):
    status = tables[0]["car_status"].set_index("veh_id")["status"].to_dict()
    assert status == {
        9001: "passed",
        9002: "passed",
        9003: "flagged",
        9004: "not testable",
        9005: "passed",
    }


def test_flagged_cars_change_only_the_all_cars_rows(tables):
    demand = tables[0]["ac_demand"]
    phev = demand[demand["vehicle_type"] == "PHEV"].groupby("cars_used")
    assert phev["cars"].unique().map(list).to_dict() == {"all cars": [4], "without flagged": [3]}
    assert phev["p99_w"].max().to_dict() == {"all cars": 6100, "without flagged": 2000}


def test_flagged_cars_are_not_in_the_other_tables(tables):
    assert "9003" not in tables[0]["leave_one_out"]["left_out"].tolist()
    assert set(tables[0]["heater_900"]["veh_id"]) == {9002}


def test_compare_notices_a_wrong_percentile(tables):
    from_sql, from_python = tables
    wrong = from_sql["ac_demand"].assign(p95_w=lambda t: t["p95_w"] + 1)
    with pytest.raises(AssertionError):
        compare({**from_sql, "ac_demand": wrong}, from_python)

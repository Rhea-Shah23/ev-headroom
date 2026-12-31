"""Run the SQL notebook and dashboard query in Spark on made-up cars and compare with Python."""

import os
import shutil

import numpy as np
import pandas as pd
import pytest

from ev_headroom.phase2_check import (
    compare,
    python_results,
    run_dashboard_query,
    run_notebook,
    start_spark,
)

if "CI" not in os.environ:  # CI must run these tests, never skip them
    pytest.importorskip("pyspark")
    if not (os.environ.get("JAVA_HOME") or shutil.which("java")):
        pytest.skip("needs Java", allow_module_level=True)


# Both edges of every range. Below 0 C is rare, so that range has enough cars but too few hours.
TEMPS = [-5.0, -0.5, 0.0, 19.5, 20.0, 29.5, 30.0, 35.0]
TEMP_CHANCES = [0.01, 0.01, 0.16, 0.16, 0.16, 0.16, 0.17, 0.17]


def made_up_car(veh_id, kind, ac_w, rows=2000, stopped=0.5, heater_w=None, seed=0):
    random = np.random.default_rng(veh_id + seed)
    return pd.DataFrame(
        {
            "veh_id": veh_id,
            "vehicle_type": kind,
            "ac_w": random.choice(ac_w, rows).astype(float),
            "heater_w": float("nan") if heater_w is None else random.choice(heater_w, rows),
            "battery_out_w": random.uniform(400, 2500, rows),
            "outside_temp_c": random.choice(TEMPS, rows, p=TEMP_CHANCES),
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
        made_up_car(9005, "EV", [0, 250, 1100], rows=12000),
        made_up_car(9006, "PHEV", [0, 700]),
        made_up_car(9007, "PHEV", [0, 900, 1500]),
        made_up_car(9008, "PHEV", [100, 600]),
    ]
    clean = pd.concat(cars, ignore_index=True).convert_dtypes(dtype_backend="pyarrow")
    path = tmp_path_factory.mktemp("spark") / "clean.parquet"
    clean.to_parquet(path, index=False)
    spark = start_spark()
    yield {
        "sql": run_notebook(spark, path),
        "python": python_results(clean),
        "dashboard": run_dashboard_query(spark),
        "filtered": run_dashboard_query(
            spark,
            "vehicle_type = 'PHEV' AND cars_used = 'all cars' AND temp_range = '4: 30 C and up'",
        ),
    }
    spark.stop()


def test_sql_matches_python(tables):
    assert all(count > 0 for count in compare(tables["sql"], tables["python"]).values())


def test_each_car_gets_the_expected_status(tables):
    status = tables["sql"]["car_status"].set_index("veh_id")["status"].to_dict()
    assert status == {
        9001: "passed",
        9002: "passed",
        9003: "flagged",
        9004: "not testable",
        9005: "passed",
        9006: "passed",
        9007: "passed",
        9008: "passed",
    }


def test_flagged_cars_change_only_the_all_cars_rows(tables):
    demand = tables["sql"]["ac_demand"]
    phev = demand[demand["vehicle_type"] == "PHEV"].groupby("cars_used")
    assert phev["cars"].unique().map(list).to_dict() == {"all cars": [7], "without flagged": [6]}
    assert phev["p99_w"].max().to_dict() == {"all cars": 6100, "without flagged": 2000}


def test_flagged_cars_are_not_in_the_other_tables(tables):
    assert "9003" not in tables["sql"]["leave_one_out"]["left_out"].tolist()
    assert set(tables["sql"]["heater_900"]["veh_id"]) == {9002}


def test_compare_notices_a_wrong_percentile(tables):
    from_sql, from_python = tables["sql"], tables["python"]
    wrong = from_sql["ac_demand"].assign(p95_w=lambda t: t["p95_w"] + 1)
    with pytest.raises(AssertionError):
        compare({**from_sql, "ac_demand": wrong}, from_python)


def test_p99_is_hidden_below_five_cars_or_ten_hours(tables):
    demand = tables["sql"]["ac_demand"]
    phev = demand["vehicle_type"] == "PHEV"
    cold = demand["temp_range"] == "1: below 0 C"
    assert (demand.loc[phev & cold, "cars"] >= 5).all()  # hidden for hours, not cars
    assert (demand.loc[~phev & ~cold, "hours"] >= 10).all()  # hidden for cars, not hours
    assert demand["p99_w"].isna().tolist() == (~phev | cold).tolist()
    assert demand[["p50_w", "p95_w"]].notna().all().all()


def test_untestable_cars_are_kept_and_counted(tables):
    demand = tables["sql"]["ac_demand"]
    phev = demand["vehicle_type"] == "PHEV"
    assert (demand.loc[phev, "untestable_cars"] == 1).all()
    assert (demand.loc[~phev, "untestable_cars"] == 0).all()


def test_dashboard_query_matches_the_notebook(tables):
    dashboard = tables["dashboard"]
    pd.testing.assert_frame_equal(dashboard.drop(columns="note"), tables["sql"]["ac_demand"])
    assert (dashboard["note"].isna() == dashboard["p99_w"].notna()).all()


def test_dashboard_filters_choose_rows_without_changing_them(tables):
    everything = tables["dashboard"].set_index(["vehicle_type", "cars_used", "temp_range"])
    [row] = tables["filtered"].to_dict("records")
    expected = everything.loc[("PHEV", "all cars", "4: 30 C and up")]
    assert row["p99_w"] == expected["p99_w"] == 6100
    assert row["cars"] == expected["cars"] == 7

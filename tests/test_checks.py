"""Tests for the time weighting and the evidence behind the flagging rules."""

import math

import pandas as pd

from ev_headroom.checks import hours_table, rule_evidence, temp_bin, weighted_percentile


def test_percentiles_are_weighted_by_time_not_rows():
    # Half of the rows say 4000 W, but they cover 4% of the time.
    watts = pd.Series([1000.0, 4000.0])
    seconds = pd.Series([240.0, 10.0])
    assert weighted_percentile(watts, seconds, 0.95) == 1000
    assert weighted_percentile(watts, seconds, 0.99) == 4000


def test_missing_values_carry_no_weight():
    watts = pd.Series([None, 500.0], dtype="double[pyarrow]")
    assert weighted_percentile(watts, pd.Series([1000.0, 1.0]), 0.5) == 500
    assert math.isnan(weighted_percentile(watts.head(1), pd.Series([1000.0]), 0.5))


def test_temperature_bins_include_their_lower_edge():
    assert temp_bin(pd.Series([-0.5, 0.0, 4.75, 5.0])).tolist() == [-5, 0, 0, 5]


def test_hours_count_only_rows_with_a_reading():
    rows = pd.DataFrame(
        {
            "veh_id": [9001, 9001],
            "outside_temp_c": [3.0, 4.0],
            "seconds": [3600.0, 3600.0],
            "heater_w": pd.Series([None, 800.0], dtype="double[pyarrow]"),
        }
    )
    (table,) = hours_table(rows, ["heater_w"])
    assert table[["temp_from_c", "hours"]].values.tolist() == [[0, 1.0]]


def car(ac_w, battery_out_w, rpm=None, speed=0.0):
    return pd.DataFrame(
        {
            "ac_w": ac_w,
            "battery_out_w": battery_out_w,
            "engine_rpm": pd.Series([rpm] * len(ac_w), dtype="double[pyarrow]"),
            "speed_kmh": speed,
            "outside_temp_c": -5.0,
            "seconds": 1.0,
        }
    )


def evidence(rows):
    return rule_evidence(rows, "ac_w", lambda temp: temp < 0)


def test_load_above_battery_output_is_caught():
    found = evidence(car([6000.0, 6000.0, 0.0, 900.0], [800.0] * 4))
    assert found["above_battery_share"] == 0.5  # 900 W is within the 500 W margin
    assert found["on_share"] == found["wrong_season_on_share"] == 0.75
    assert (found["commonest_on_w"], found["commonest_on_share"]) == (6000, 2 / 3)


def test_battery_rule_ignores_moving_cars_and_running_engines():
    assert evidence(car([6000.0], [800.0], rpm=1200.0))["stopped_hours"] == 0
    assert evidence(car([6000.0], [800.0], speed=30.0))["stopped_hours"] == 0
    assert math.isnan(evidence(car([6000.0], [800.0], speed=30.0))["above_battery_share"])

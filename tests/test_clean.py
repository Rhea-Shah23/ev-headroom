"""Tests for loading and cleaning, run on the hand-made fixture."""

from pathlib import Path

import pandas as pd
import pyarrow.compute as pc
import pytest

from ev_headroom.clean import TRIP, add_seconds, drop_bad_rows, per_minute, to_watts
from ev_headroom.load import read_week

FIXTURE = Path(__file__).parent / "fixtures" / "handmade_trips_not_ved.csv"


@pytest.fixture
def raw():
    rows, _ = read_week(FIXTURE, [9001, 9002, 9003])
    return rows


@pytest.fixture
def clean(raw):
    return add_seconds(to_watts(raw))


def trip(rows, veh_id, number):
    return rows[(rows["veh_id"] == veh_id) & (rows["trip"] == number)]


def stored(series):
    """The Arrow data behind a column. pa.array(series) would turn NaN into null and hide a bug."""
    assert isinstance(series.dtype, pd.ArrowDtype), "plain pandas columns have no real null"
    return series.array.__arrow_array__()


def nan_count(series):
    return pc.sum(pc.is_nan(stored(series))).as_py()


def test_nan_becomes_null_on_load(raw):
    # 6 rows of cars 9001 and 9002, and 3 rows of car 9003, have "NaN" in the file.
    assert stored(raw["heater_power_w"]).null_count == 9
    assert nan_count(raw["heater_power_w"]) == 0


def test_nulls_survive_cleaning(clean):
    assert stored(clean["heater_w"]).null_count == 9
    assert nan_count(clean["heater_w"]) == 0
    assert stored(clean["ac_w"]).null_count == 0


def test_only_the_requested_cars_are_kept():
    rows, rows_read = read_week(FIXTURE, [9001])
    assert set(rows["veh_id"]) == {9001}
    assert (len(rows), rows_read) == (3, 13)


def test_kw_and_w_give_the_same_result(clean):
    from_kw, from_w = trip(clean, 9001, 1), trip(clean, 9002, 1)
    assert from_kw["ac_w"].tolist() == from_w["ac_w"].tolist() == [1200, 1200, 1200]


def test_ac_in_both_units_is_an_error(raw):
    with pytest.raises(ValueError, match="both kW and W"):
        to_watts(raw.assign(ac_power_w=1.0))


def test_discharging_battery_gives_positive_power(clean):
    # The fixture has -30 A at 360 V.
    assert trip(clean, 9003, 1)["battery_out_w"].tolist() == [10800] * 3


def test_no_value_is_carried_across_trips(clean):
    # Trip 1 ends with the heater at 1000 W. Trip 2 starts with no heater value.
    assert trip(clean, 9003, 1)["heater_w"].iloc[-1] == 1000
    assert trip(clean, 9003, 2)["heater_w"].isna().tolist() == [True, False, True, True]


def test_last_row_of_each_trip_counts_for_no_time(clean):
    assert clean.groupby(TRIP)["seconds"].last().eq(0).all()


def test_no_row_counts_longer_than_the_cap(clean):
    # The gap before the last row is 20 minutes.
    assert trip(clean, 9003, 2)["gap_s"].tolist() == [60, 60, 1200, 0]
    assert trip(clean, 9003, 2)["seconds"].tolist() == [60, 60, 60, 0]


def test_seconds_do_not_depend_on_row_order(raw, clean):
    shuffled = add_seconds(to_watts(raw.sample(frac=1, random_state=0)))
    pd.testing.assert_frame_equal(shuffled, clean)


def test_dropped_rows_are_counted_once_by_reason(clean):
    bad = pd.concat([clean, clean.head(1).assign(outside_temp_c=None)], ignore_index=True)
    kept, counts = drop_bad_rows(bad)
    assert counts == {"repeated timestamp in a trip": 1, "no outside temperature": 0}
    assert len(kept) == len(clean)


def test_minutes_without_rows_are_absent_not_filled(clean):
    minutes = trip(per_minute(clean), 9003, 2)
    assert minutes["minute"].tolist() == [0, 1, 2, 22]
    assert stored(minutes["heater_w"]).to_pylist() == [None, 2000, None, None]

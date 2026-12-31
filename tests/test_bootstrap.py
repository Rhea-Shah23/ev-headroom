"""Tests for the p99 range and for the minimum data behind any p99."""

import math

import numpy as np
import pandas as pd

from ev_headroom.checks import p99_if_enough
from ev_headroom.phase3_report import bootstrap_p99, top_cars


def cars(watts_by_car, hours_each=1.0):
    """One row per reading, with each car's time split evenly over its readings."""
    return pd.DataFrame(
        [
            {"veh_id": veh_id, "ac_w": float(w), "seconds": hours_each * 3600 / len(watts)}
            for veh_id, watts in watts_by_car.items()
            for w in watts
        ]
    )


def test_same_seed_gives_the_same_fleets():
    rows = cars({1: [100], 2: [200], 3: [300]})
    first = bootstrap_p99(rows, "ac_w", seed=7, resamples=200)
    assert (first == bootstrap_p99(rows, "ac_w", seed=7, resamples=200)).all()
    assert (first != bootstrap_p99(rows, "ac_w", seed=8, resamples=200)).any()


def test_whole_cars_are_drawn_not_rows():
    # One car of three always reads 5000 W. Drawing 3 cars misses it (2/3)^3 = 30% of the time.
    # Drawing from the 300 rows would practically never miss it.
    rows = cars({1: [0] * 100, 2: [100] * 100, 3: [5000] * 100})
    fleets = bootstrap_p99(rows, "ac_w", resamples=5000)
    assert set(np.unique(fleets)) == {0, 100, 5000}
    assert abs((fleets < 5000).mean() - (2 / 3) ** 3) < 0.03


def test_each_drawn_car_brings_its_own_hours():
    # Car 2 has 1 of 200 hours, so its 5000 W is above p99 unless it is every car drawn.
    rows = pd.concat([cars({1: [100]}, hours_each=199), cars({2: [5000]}, hours_each=1)])
    fleets = bootstrap_p99(rows, "ac_w", resamples=4000)
    assert abs((fleets == 5000).mean() - 0.25) < 0.03


def test_top_cars_puts_the_most_time_at_p99_first():
    rows = cars({1: [0, 0], 2: [0, 900], 3: [0, 0, 0, 900]})
    table = top_cars(rows, "ac_w")
    assert table["veh_id"].tolist() == [2, 3, 1]
    assert table["minutes_at_or_above_p99"].tolist() == [30, 15, 0]


def test_p99_needs_five_cars_and_ten_hours():
    five = {veh_id: [500] for veh_id in range(5)}
    four = {veh_id: [500] for veh_id in range(4)}
    assert p99_if_enough(cars(five, hours_each=2.0), "ac_w") == 500
    assert math.isnan(p99_if_enough(cars(five, hours_each=1.99), "ac_w"))
    assert math.isnan(p99_if_enough(cars(four, hours_each=100), "ac_w"))

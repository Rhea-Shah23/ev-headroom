"""Checks that the hand-made fixture has the shape of a VED file and cannot pass for one."""

import csv
from pathlib import Path

import pytest

from ev_headroom.schema import CSV_COLUMNS, DAY_NUM, SIGNALS, TIMESTAMP_MS, TRIP_KEY

FIXTURE = Path(__file__).parent / "fixtures" / "handmade_trips_not_ved.csv"
HIGHEST_REAL_VEH_ID = 630


@pytest.fixture
def rows():
    with FIXTURE.open(newline="") as f:
        return list(csv.DictReader(f))


def test_fixture_header_matches_schema(rows):
    assert tuple(rows[0]) == CSV_COLUMNS


def test_columns_we_use_exist_in_the_header():
    assert {*TRIP_KEY, DAY_NUM, TIMESTAMP_MS, *SIGNALS.values()} <= set(CSV_COLUMNS)


def test_vehicle_ids_cannot_be_mistaken_for_real_ones(rows):
    assert all(int(row["VehId"]) > HIGHEST_REAL_VEH_ID for row in rows)


def test_time_increases_within_each_trip(rows):
    last_seen = {}
    for row in rows:
        trip = tuple(row[column] for column in TRIP_KEY)
        timestamp = int(row[TIMESTAMP_MS])
        assert timestamp > last_seen.get(trip, -1)
        last_seen[trip] = timestamp

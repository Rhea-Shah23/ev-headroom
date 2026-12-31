"""Turn raw rows into signals in watts, each with the time it counts for."""

import pandas as pd

TRIP = ["veh_id", "trip"]

# AC, heater and outside temperature update about once every 60 s, so one reading is allowed
# to stand for at most one update. A longer gap means rows are missing.
MAX_ROW_SECONDS = 60


def to_watts(rows):
    """The only place where power units are converted. Adds ac_w, heater_w and battery_out_w."""
    if (rows["ac_power_kw"].notna() & rows["ac_power_w"].notna()).any():
        raise ValueError("A row reports AC in both kW and W")
    return rows.assign(
        ac_w=rows["ac_power_w"].astype("double[pyarrow]").fillna(rows["ac_power_kw"] * 1000),
        heater_w=rows["heater_power_w"].astype("double[pyarrow]"),
        # VED current is negative when the battery discharges. Flip it: positive is power out.
        battery_out_w=-rows["battery_current_a"] * rows["battery_voltage_v"],
    )


def add_seconds(rows, max_seconds=MAX_ROW_SECONDS):
    """Add how long each row counts for: the time to the next row of the same trip, capped.

    The last row of a trip has no next row, so it counts for 0 s.
    """
    rows = rows.sort_values([*TRIP, "timestamp_ms"], ignore_index=True)
    next_timestamp = rows.groupby(TRIP)["timestamp_ms"].shift(-1)
    seconds = ((next_timestamp - rows["timestamp_ms"]) / 1000).astype("float64").fillna(0)
    return rows.assign(gap_s=seconds, seconds=seconds.clip(upper=max_seconds))


def drop_bad_rows(rows):
    """Drop rows that cannot be used. Return the rest and a count for each reason."""
    reasons = {
        "repeated timestamp in a trip": rows.duplicated([*TRIP, "timestamp_ms"]),
        "no outside temperature": rows["outside_temp_c"].isna(),
    }
    dropped = pd.Series(False, index=rows.index)
    counts = {}
    for reason, bad in reasons.items():
        counts[reason] = int((bad & ~dropped).sum())
        dropped |= bad
    return rows[~dropped], counts


def per_minute(rows):
    """One row per trip minute: seconds covered and the time-weighted mean of each signal.

    Minutes with no rows are absent. Nothing is filled in.
    """
    keys = [*TRIP, "minute"]
    rows = rows.assign(minute=rows["timestamp_ms"] // 60_000)
    out = rows.groupby(keys)["seconds"].sum().to_frame()
    for signal in ("outside_temp_c", "ac_w", "heater_w"):
        weight = rows["seconds"].where(rows[signal].notna())
        sums = pd.DataFrame({"x": (rows[signal] * weight).astype("float64"), "w": weight})
        totals = sums.groupby([rows[k] for k in keys])[["x", "w"]].sum()
        out[signal] = totals["x"] / totals["w"].where(totals["w"] > 0)
    # Back to real nulls: 0 seconds of a signal means no value, not NaN.
    return out.reset_index().convert_dtypes(dtype_backend="pyarrow")

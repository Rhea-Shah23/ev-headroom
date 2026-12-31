"""Time-weighted summaries, and the evidence behind each rule for flagging a bad signal.

The rules here only measure. Nothing is excluded, and no car ID appears in this file.
"""

import numpy as np

TEMP_BIN_C = 5
# A p99 from less than this is not shown. Chosen by Rhea.
MIN_CARS_FOR_P99 = 5
MIN_HOURS_FOR_P99 = 10


def weighted_percentile(values, seconds, q):
    """Smallest value that covers at least a share q of the time."""
    usable = values.notna() & (seconds > 0)
    values = values[usable].to_numpy(dtype="float64")
    seconds = seconds[usable].to_numpy(dtype="float64")
    if len(values) == 0:
        return np.nan
    order = np.argsort(values)
    covered = np.cumsum(seconds[order])
    return values[order][np.searchsorted(covered, q * covered[-1])]


def p99_if_enough(rows, signal):
    """p99 of a signal, or NaN if the rows cover too few cars or hours to show one."""
    enough = (
        rows["veh_id"].nunique() >= MIN_CARS_FOR_P99
        and rows["seconds"].sum() / 3600 >= MIN_HOURS_FOR_P99
    )
    return weighted_percentile(rows[signal], rows["seconds"], 0.99) if enough else np.nan


def share_of_time(condition, seconds):
    """Share of the time for which the condition holds, or NaN if there is no time."""
    total = seconds.sum()
    return seconds[condition.fillna(False).astype(bool)].sum() / total if total > 0 else np.nan


def temp_bin(temps):
    """Lower edge of the bin: 5 means 5 C up to but not including 10 C."""
    return (temps.astype("float64") // TEMP_BIN_C * TEMP_BIN_C).astype("Int64")


def hours_table(rows, signals):
    """Hours with a reading, for each car, signal and outside temperature bin."""
    tables = []
    for signal in signals:
        has = rows[rows[signal].notna()]
        keys = [has["veh_id"], temp_bin(has["outside_temp_c"]).rename("temp_from_c")]
        hours = has.groupby(keys)["seconds"].sum() / 3600
        tables.append(hours.rename("hours").reset_index().assign(signal=signal))
    return tables


def rule_evidence(car, signal, wrong_season):
    """The number each rule looks at, for one signal of one car.

    wrong_season marks rows where the signal should mostly be off.
    """
    car = car[car[signal].notna()]
    # Stopped with the engine off, the battery is the only source of power, so no single load
    # can exceed what it puts out. EVs report no engine speed. The 500 W margin allows for
    # current, voltage and climate power being sampled at different moments.
    on_battery = car[
        (car["speed_kmh"] == 0) & (car["engine_rpm"].fillna(0) == 0) & car["battery_out_w"].notna()
    ]
    off_season = car[wrong_season(car["outside_temp_c"])]
    on = car[car[signal] > 0]
    usual = on.groupby(signal)["seconds"].sum()
    return {
        "hours": car["seconds"].sum() / 3600,
        "stopped_hours": on_battery["seconds"].sum() / 3600,
        "above_battery_share": share_of_time(
            on_battery[signal] > on_battery["battery_out_w"] + 500, on_battery["seconds"]
        ),
        "on_share": share_of_time(car[signal] > 0, car["seconds"]),
        "wrong_season_hours": off_season["seconds"].sum() / 3600,
        "wrong_season_on_share": share_of_time(off_season[signal] > 0, off_season["seconds"]),
        # A real load varies. One exact value for most of the "on" time looks like a default.
        "commonest_on_w": usual.idxmax() if len(usual) else np.nan,
        "commonest_on_share": usual.max() / usual.sum() if len(usual) else np.nan,
    }

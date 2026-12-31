"""Build every Phase 1 table from the raw files.

Usage: python -m ev_headroom.phase1_report
"""

from pathlib import Path

import pandas as pd

from ev_headroom.checks import hours_table, rule_evidence, weighted_percentile
from ev_headroom.clean import MAX_ROW_SECONDS, TRIP, add_seconds, drop_bad_rows, to_watts
from ev_headroom.load import read_plug_in_types, read_weeks

RAW = Path("data/raw")
OUT = Path("docs/phase1")
SIGNALS = ["ac_w", "heater_w"]
CAPS = [1, 5, 10, 30, 60, 120, None]
WRONG_SEASON = {"ac_w": lambda temp: temp < 0, "heater_w": lambda temp: temp >= 20}


def save(table, name):
    table.to_csv(OUT / f"{name}.csv", index=False, float_format="%.3f")


def date_of(day_num):
    return (pd.Timestamp("2017-11-01") + pd.to_timedelta(float(day_num) - 1, unit="D")).date()


def describe_car(car):
    heater = car[car["heater_w"].notna()]
    return {
        "type": car["type"].iloc[0],
        "trips": car["trip"].nunique(),
        "hours": car["seconds"].sum() / 3600,
        "first_day": date_of(car["day_num"].min()),
        "last_day": date_of(car["day_num"].max()),
        "ac_column": "kW" if car["ac_power_kw"].notna().any() else "W",
        "heater_hours": heater["seconds"].sum() / 3600,
        "heater_first_day": date_of(heater["day_num"].min()) if len(heater) else None,
        "heater_max_w": heater["heater_w"].max() if len(heater) else None,
        # Implied current is only constant if the "power" is really battery voltage.
        "ac_amps_p5": weighted_percentile(
            car["ac_w"] / car["battery_voltage_v"], car["seconds"], 0.05
        ),
        "ac_amps_p95": weighted_percentile(
            car["ac_w"] / car["battery_voltage_v"], car["seconds"], 0.95
        ),
    }


def cap_sensitivity(rows):
    """Percentiles by type, signal and 10 C bin, for several limits on how long a row counts."""
    ten_c = (rows["outside_temp_c"].astype("float64") // 10 * 10).astype("Int64")
    out = []
    for signal in SIGNALS:
        has = rows[rows[signal].notna()]
        for (kind, temp), group in has.groupby([has["type"], ten_c.rename("temp_from_c")]):
            for cap in CAPS:
                seconds = group["gap_s"].clip(upper=cap)
                out.append(
                    {
                        "type": kind,
                        "signal": signal,
                        "temp_from_c": temp,
                        "cap_s": cap or "none",
                        "hours": seconds.sum() / 3600,
                        **{
                            f"p{int(q * 100)}_w": weighted_percentile(group[signal], seconds, q)
                            for q in (0.5, 0.95, 0.99)
                        },
                    }
                )
    return pd.DataFrame(out)


def facts(rows):
    """Single numbers quoted in docs/phase1.md."""
    trips = rows.groupby(TRIP)
    long_gaps = rows.loc[rows["gap_s"] > MAX_ROW_SECONDS, "gap_s"]
    result = {
        "trips": trips.ngroups,
        "hours with no cap": rows["gap_s"].sum() / 3600,
        **{f"hours with {c} s cap": rows["gap_s"].clip(upper=c).sum() / 3600 for c in CAPS if c},
        "gaps longer than the cap": len(long_gaps),
        "hours inside those gaps": long_gaps.sum() / 3600,
        "median seconds between rows": rows.loc[rows["gap_s"] > 0, "gap_s"].median(),
        "share of trips whose first timestamp is 0": (trips["timestamp_ms"].min() == 0).mean(),
        "share of trips whose first row is stopped": (trips["speed_kmh"].first() == 0).mean(),
        "median speed in first row (km/h)": trips["speed_kmh"].first().median(),
        "trips with only some AC values missing": partly_missing(rows, "ac_w"),
        "trips with only some heater values missing": partly_missing(rows, "heater_w"),
    }
    for signal in (*SIGNALS, "outside_temp_c"):
        has = rows[rows[signal].notna()]
        changed = has[has.groupby(TRIP)[signal].diff().fillna(0) != 0]
        between = changed.groupby(TRIP)["timestamp_ms"].diff().dropna() / 1000
        result[f"median seconds between changes in {signal}"] = between.median()
    fast_ev = rows[(rows["type"] == "EV") & (rows["speed_kmh"] > 60)]
    result["median EV battery_out_w above 60 km/h"] = fast_ev["battery_out_w"].median()
    return pd.DataFrame({"fact": result.keys(), "value": [float(v) for v in result.values()]})


def partly_missing(rows, signal):
    present = rows[signal].notna().groupby([rows[k] for k in TRIP]).mean()
    return ((present > 0) & (present < 1)).sum()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    types = read_plug_in_types(RAW / "archives" / "VED_Static_Data_PHEV_EV.xlsx")
    raw, rows_read = read_weeks(RAW / "dynamic", types, workers=4)
    rows = add_seconds(to_watts(raw))
    rows["type"] = rows["veh_id"].map(types).astype(str)

    save(facts(rows), "facts")
    cars = {veh_id: car for veh_id, car in rows.groupby("veh_id")}
    save(pd.DataFrame([{"veh_id": v, **describe_car(c)} for v, c in cars.items()]), "cars")

    kept, dropped = drop_bad_rows(rows)
    reasons = {"not a plug-in car": rows_read - len(raw), **dropped, "kept": len(kept)}
    save(pd.DataFrame({"reason": reasons.keys(), "rows": reasons.values()}), "rows_dropped")

    kept = kept.assign(both_w=kept["ac_w"] + kept["heater_w"])
    hours = pd.concat(hours_table(kept, ["outside_temp_c", "battery_out_w", *SIGNALS, "both_w"]))
    hours.insert(1, "type", hours["veh_id"].map(types))
    save(hours[["veh_id", "type", "signal", "temp_from_c", "hours"]], "hours")

    save(cap_sensitivity(kept), "cap_sensitivity")
    evidence = [
        {"signal": s, "veh_id": v, "type": types[v], **rule_evidence(c, s, WRONG_SEASON[s])}
        for s in SIGNALS
        for v, c in cars.items()
        if c[s].notna().any()
    ]
    save(pd.DataFrame(evidence), "rule_evidence")
    print(f"Wrote tables to {OUT}")


if __name__ == "__main__":
    main()

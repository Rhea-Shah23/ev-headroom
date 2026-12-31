"""How far can the hot-weather PHEV p99 be trusted? Builds the tables and the headline chart.

Usage: python -m ev_headroom.phase3_report
Needs `pip install -e ".[plot]"`. Reads all 54 weeks and saves to docs/phase3/.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from ev_headroom.checks import p99_if_enough, weighted_percentile
from ev_headroom.phase2_check import car_status, load_clean

OUT = Path("docs/phase3")
SEED = 0
RESAMPLES = 10_000


def bootstrap_p99(rows, signal, seed=SEED, resamples=RESAMPLES):
    """p99 of many made-up fleets, each drawn from the real cars with replacement.

    Whole cars are drawn, not rows. Rows of one car are alike, so drawing rows would treat
    thousands of readings from one driver as if they were thousands of separate drivers.
    """
    # Seconds at each power level (columns) for each car (rows). A fleet is then a sum of rows.
    seconds = rows.pivot_table(
        index="veh_id", columns=signal, values="seconds", aggfunc="sum", fill_value=0
    )
    watts = pd.Series(seconds.columns.to_numpy(dtype="float64"))
    seconds = seconds.to_numpy(dtype="float64")
    cars = len(seconds)
    random = np.random.default_rng(seed)
    return np.array(
        [
            weighted_percentile(watts, pd.Series(seconds[drawn].sum(axis=0)), 0.99)
            for drawn in random.integers(0, cars, size=(resamples, cars))
        ]
    )


def top_cars(rows, signal):
    """Minutes each car spends at or above the group's p99, most first."""
    p99 = weighted_percentile(rows[signal], rows["seconds"], 0.99)
    top = rows[rows[signal] >= p99].groupby("veh_id")["seconds"].sum() / 60
    hours = rows.groupby("veh_id")["seconds"].sum() / 3600
    table = pd.DataFrame({"hours": hours, "minutes_at_or_above_p99": top}).fillna(0.0)
    return table.sort_values("minutes_at_or_above_p99", ascending=False).reset_index()


def summarize(name, rows, signal):
    fleets = bootstrap_p99(rows, signal)
    low, high = np.quantile(fleets, [0.025, 0.975])
    return {
        "cars_used": name,
        "cars": rows["veh_id"].nunique(),
        "hours": round(rows["seconds"].sum() / 3600, 2),
        "p99_w": round(p99_if_enough(rows, signal)),
        "low_w": round(low),
        "high_w": round(high),
    }


def draw(ranges, path):
    """The headline chart: p99 and its 95% range, with and without flagged cars."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, grid = "#191919", "#666666", "#e7e7e7"
    chosen = ranges.set_index("cars_used").loc[["all cars", "without flagged"]]
    names = ["Every car", "Impossible signal\nremoved"]
    raw, checked = (f"{watts / 1000:.1f}" for watts in chosen["p99_w"])

    fig, ax = plt.subplots(figsize=(9, 4.1), dpi=160)
    for y, name, color, row in zip(
        [1, 0], names, ["#f47230", "#257de0"], chosen.itertuples(), strict=True
    ):
        ax.plot([row.low_w, row.high_w], [y, y], color=color, lw=2, solid_capstyle="round")
        ax.plot(row.p99_w, y, "o", ms=12, color=color, mec="white", mew=2)
        ax.annotate(
            f"{row.p99_w:,} W", (row.p99_w, y), (0, 12), textcoords="offset points",
            ha="center", color=ink, fontsize=12, fontweight="bold",
        )  # fmt: skip
        for edge in (row.low_w, row.high_w):
            ax.annotate(
                f"{edge:,}", (edge, y), (0, -17), textcoords="offset points",
                ha="center", color=muted, fontsize=9.5,
            )  # fmt: skip
        ax.annotate(
            name, (0, y), (-12, 4), xycoords=("axes fraction", "data"),
            textcoords="offset points", ha="right", va="center", color=ink, fontsize=11,
        )  # fmt: skip
        ax.annotate(
            f"{row.cars} cars, {row.hours:.1f} h", (0, y), (-12, -22),
            xycoords=("axes fraction", "data"), textcoords="offset points",
            ha="right", va="center", color=muted, fontsize=9.5,
        )  # fmt: skip
    ax.set(xlim=(0, 7000), ylim=(-0.55, 1.5), yticks=[])
    ax.set_xticks(range(0, 7001, 1000), [f"{watts:,}" for watts in range(0, 7001, 1000)])
    ax.set_xlabel("AC power, W", color=muted)
    ax.tick_params(colors=muted, length=0)
    ax.grid(axis="x", color=grid, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    fig.subplots_adjust(left=0.19, right=0.97, top=0.76, bottom=0.25)
    fig.text(
        0.02, 0.93, f"One car's bad signal lifts hot-weather AC p99 from {checked} to {raw} kW",
        fontsize=14, fontweight="bold", color=ink,
    )  # fmt: skip
    fig.text(
        0.02, 0.86, "Plug-in hybrids at 30 °C and up, weighted by driving time", color=muted
    )  # fmt: skip
    fig.text(
        0.02, 0.03,
        "Dot: measured p99. Line: 95% range from redrawing the set of cars 10,000 times. "
        "The top line is long because\nsome draws miss the car with the bad signal. "
        "Data: Vehicle Energy Dataset, 2017 to 2018, Ann Arbor, Michigan.",
        fontsize=8.5, color=muted, linespacing=1.4,
    )  # fmt: skip
    fig.savefig(path, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def main():
    clean = load_clean()
    clean = clean[clean["ac_w"].notna() & (clean["seconds"] > 0)]
    status = car_status(clean)
    flagged = status.loc[status["status"] == "flagged", "veh_id"]
    hot = clean[(clean["vehicle_type"] == "PHEV") & (clean["outside_temp_c"] >= 30)]
    good = hot[~hot["veh_id"].isin(flagged)]

    by_car = top_cars(good, "ac_w")
    top_two = by_car["veh_id"].head(2).tolist()
    ranges = pd.DataFrame(
        [
            summarize("all cars", hot, "ac_w"),
            summarize("without flagged", good, "ac_w"),
            summarize(
                f"without flagged, {top_two[0]} or {top_two[1]}",
                good[~good["veh_id"].isin(top_two)],
                "ac_w",
            ),
        ]
    )
    print("Flagged cars with driving here:", sorted(set(hot["veh_id"]) & set(flagged)))
    print(by_car.to_string(index=False))
    print(ranges.to_string(index=False))

    OUT.mkdir(parents=True, exist_ok=True)
    ranges.to_csv(OUT / "p99_ranges.csv", index=False)
    by_car.to_csv(OUT / "top_cars.csv", index=False, float_format="%.2f")
    draw(ranges, OUT / "headline.png")


if __name__ == "__main__":
    main()

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

CARS = [537, 457]  # suspicious car, comparison car
AC = "Air Conditioning Power[kW]"
OAT = "OAT[DegC]"

files = sorted(Path("data/raw/dynamic").rglob("VED_*.csv"))
frames = []
for f in files:
    week = pd.read_csv(f, usecols=["VehId", OAT, AC])
    frames.append(week[week["VehId"].isin(CARS)])
data = pd.concat(frames)

for car in CARS:
    rows = data[data["VehId"] == car]
    plt.scatter(rows[OAT], rows[AC], s=4, alpha=0.3, label=f"Car {car}")
plt.xlabel("Outside temperature (C)")
plt.ylabel("Reported AC power (kW)")
plt.legend()
plt.savefig("ac_check.png", dpi=150)

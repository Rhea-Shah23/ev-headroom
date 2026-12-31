# Databricks notebook source
# MAGIC %md
# MAGIC # Phase 1: load VED into Delta tables
# MAGIC
# MAGIC Run on Databricks for four weeks so far. The cleaning code has been run locally on all 54.
# MAGIC
# MAGIC 1. Open this repository as a Git folder.
# MAGIC 2. Create the volume named below. Upload `VED_Static_Data_PHEV_EV.xlsx` and the weekly CSVs.
# MAGIC    Start with four weeks, two in winter and two in summer.
# MAGIC 3. Run all cells. Each run replaces the tables.

# COMMAND ----------

# MAGIC %pip install openpyxl

# COMMAND ----------

import sys

import pandas as pd

sys.path.insert(0, "../src")

from ev_headroom.clean import add_seconds, drop_bad_rows, per_minute, to_watts
from ev_headroom.load import read_plug_in_types, read_weeks

SCHEMA = "workspace.default"
VOLUME = "/Volumes/workspace/default/ved"

# COMMAND ----------

types = read_plug_in_types(f"{VOLUME}/VED_Static_Data_PHEV_EV.xlsx")
raw, rows_read = read_weeks(VOLUME, types)
clean, dropped = drop_bad_rows(add_seconds(to_watts(raw)))
clean = clean.assign(vehicle_type=clean["veh_id"].map(types).astype(str))
reasons = {"not a plug-in car": rows_read - len(raw), **dropped, "kept": len(clean)}

# COMMAND ----------

# Parquet keeps missing values as real nulls on the way into Spark.
tables = {
    "ved_raw": raw,
    "ved_clean": clean,
    "ved_trip_minutes": per_minute(clean),
    "ved_rows_dropped": pd.DataFrame({"reason": reasons.keys(), "n_rows": reasons.values()}),
}
for name, table in tables.items():
    path = f"{VOLUME}/{name}.parquet"
    table.to_parquet(path, index=False)
    spark.read.parquet(path).write.mode("overwrite").saveAsTable(f"{SCHEMA}.{name}")  # noqa: F821

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Both counts of NaN must be 0. Missing values should be null instead.
# MAGIC SELECT count_if(isnan(ac_w)) AS ac_nan, count_if(isnan(heater_w)) AS heater_nan,
# MAGIC        count_if(heater_w IS NULL) AS heater_null, sum(seconds) / 3600 AS hours
# MAGIC FROM workspace.default.ved_clean

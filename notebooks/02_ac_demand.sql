-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Phase 2: AC demand by outside temperature
-- MAGIC
-- MAGIC Reads `workspace.default.ved_clean`, made by `01_ingest_databricks`. Choose Run all.
-- MAGIC Nothing is written: the views below disappear when the session ends.
-- MAGIC
-- MAGIC All percentiles are weighted by time: p99 is the smallest power that covers at least 99% of
-- MAGIC the hours. Each row counts until the next row of its trip, for at most 60 s.
-- MAGIC
-- MAGIC p99 is blank when it would rest on fewer than 5 cars or 10 hours.

-- COMMAND ----------

-- on_battery: stopped with the engine off, so the battery is the only source of power.
-- EVs have no engine speed, so a missing value counts as engine off.
CREATE OR REPLACE TEMPORARY VIEW climate AS
SELECT
  veh_id,
  vehicle_type,
  ac_w,
  heater_w,
  battery_out_w,
  seconds,
  CASE
    WHEN outside_temp_c < 0 THEN '1: below 0 C'
    WHEN outside_temp_c < 20 THEN '2: 0 to 20 C'
    WHEN outside_temp_c < 30 THEN '3: 20 to 30 C'
    ELSE '4: 30 C and up'
  END AS temp_range,
  speed_kmh = 0 AND coalesce(engine_rpm, 0) = 0 AND battery_out_w IS NOT NULL AS on_battery
FROM workspace.default.ved_clean
WHERE ac_w IS NOT NULL AND seconds > 0

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Rule A: is the AC signal possible?
-- MAGIC
-- MAGIC A car is flagged if its AC reads more than 500 W above total battery output for more than
-- MAGIC half of its on-battery time. With under 2 minutes of that time it is not testable.

-- COMMAND ----------

CREATE OR REPLACE TEMPORARY VIEW car_status AS
WITH evidence AS (
  SELECT
    veh_id,
    vehicle_type,
    sum(seconds) AS total_s,
    sum(CASE WHEN on_battery THEN seconds ELSE 0 END) AS tested_s,
    sum(CASE WHEN on_battery AND ac_w > battery_out_w + 500 THEN seconds ELSE 0 END) AS above_s
  FROM climate
  GROUP BY veh_id, vehicle_type
)
SELECT
  veh_id,
  vehicle_type,
  CASE
    WHEN tested_s < 120 THEN 'not testable'
    WHEN above_s > 0.5 * tested_s THEN 'flagged'
    ELSE 'passed'
  END AS status,
  total_s / 3600 AS hours,
  tested_s / 60 AS tested_minutes,
  100 * above_s / nullif(tested_s, 0) AS above_battery_pct
FROM evidence

-- COMMAND ----------

SELECT
  veh_id,
  vehicle_type,
  status,
  round(hours, 2) AS hours,
  round(tested_minutes, 1) AS tested_minutes,
  round(above_battery_pct, 1) AS above_battery_pct
FROM car_status
ORDER BY status, veh_id

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## AC power by temperature, with and without flagged cars
-- MAGIC
-- MAGIC Cars that are not testable stay in both versions, and `untestable_cars` counts them. EV rows are
-- MAGIC a case study of one model, mostly two cars, so they never get a p99.

-- COMMAND ----------

WITH versions AS (
  SELECT 'all cars' AS cars_used, climate.*, car_status.status
  FROM climate
  JOIN car_status ON climate.veh_id = car_status.veh_id
  UNION ALL
  SELECT 'without flagged' AS cars_used, climate.*, car_status.status
  FROM climate
  JOIN car_status ON climate.veh_id = car_status.veh_id
  WHERE car_status.status <> 'flagged'
),
running AS (
  SELECT
    *,
    sum(seconds) OVER (PARTITION BY cars_used, vehicle_type, temp_range ORDER BY ac_w) AS covered_s,
    sum(seconds) OVER (PARTITION BY cars_used, vehicle_type, temp_range) AS total_s
  FROM versions
)
SELECT
  vehicle_type,
  temp_range,
  cars_used,
  count(DISTINCT veh_id) AS cars,
  count(DISTINCT CASE WHEN status = 'not testable' THEN veh_id END) AS untestable_cars,
  round(sum(seconds) / 3600, 2) AS hours,
  round(min(CASE WHEN covered_s >= 0.50 * total_s THEN ac_w END)) AS p50_w,
  round(min(CASE WHEN covered_s >= 0.95 * total_s THEN ac_w END)) AS p95_w,
  CASE
    WHEN count(DISTINCT veh_id) >= 5 AND sum(seconds) >= 10 * 3600
    THEN round(min(CASE WHEN covered_s >= 0.99 * total_s THEN ac_w END))
  END AS p99_w
FROM running
GROUP BY vehicle_type, temp_range, cars_used
ORDER BY vehicle_type, temp_range, cars_used

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## PHEVs at 30 C and up: leave one car out
-- MAGIC
-- MAGIC Flagged cars are already removed. The first row keeps every remaining car.

-- COMMAND ----------

WITH hot AS (
  SELECT climate.veh_id, climate.ac_w, climate.seconds
  FROM climate
  JOIN car_status ON climate.veh_id = car_status.veh_id
  WHERE climate.vehicle_type = 'PHEV'
    AND climate.temp_range = '4: 30 C and up'
    AND car_status.status <> 'flagged'
),
choices AS (
  SELECT 'none' AS left_out, CAST(NULL AS BIGINT) AS veh_id, 0 AS left_out_s
  UNION ALL
  SELECT CAST(veh_id AS STRING) AS left_out, veh_id, sum(seconds) AS left_out_s
  FROM hot
  GROUP BY veh_id
),
running AS (
  SELECT
    choices.left_out,
    choices.left_out_s,
    hot.veh_id,
    hot.ac_w,
    hot.seconds,
    sum(hot.seconds) OVER (PARTITION BY choices.left_out ORDER BY hot.ac_w) AS covered_s,
    sum(hot.seconds) OVER (PARTITION BY choices.left_out) AS total_s
  FROM choices
  JOIN hot ON choices.veh_id IS NULL OR hot.veh_id <> choices.veh_id
),
p99 AS (
  SELECT
    left_out,
    left_out_s / 3600 AS hours_removed,
    sum(seconds) / 3600 AS hours_left,
    CASE
      WHEN count(DISTINCT veh_id) >= 5 AND sum(seconds) >= 10 * 3600
      THEN round(min(CASE WHEN covered_s >= 0.99 * total_s THEN ac_w END))
    END AS p99_w
  FROM running
  GROUP BY left_out, left_out_s
)
SELECT
  left_out,
  round(hours_removed, 2) AS hours_removed,
  round(hours_left, 2) AS hours_left,
  p99_w,
  p99_w - max(CASE WHEN left_out = 'none' THEN p99_w END) OVER () AS change_w
FROM p99
ORDER BY left_out <> 'none', p99_w, left_out

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Is a heater reading of exactly 900 W real?
-- MAGIC
-- MAGIC While a car is on battery, battery output minus AC is all that is left for the heater and
-- MAGIC everything else. A real 900 W heater needs at least 900 W left, and more than when the same
-- MAGIC car's heater reads 0 W. Flagged cars are removed because their AC reading is wrong.

-- COMMAND ----------

WITH readings AS (
  SELECT
    climate.veh_id,
    CASE
      WHEN heater_w = 0 THEN '0 W'
      WHEN heater_w = 900 THEN '900 W exactly'
      WHEN heater_w > 900 THEN 'above 900 W'
      ELSE 'between 0 and 900 W'
    END AS heater_reading,
    battery_out_w - ac_w AS left_w,
    seconds
  FROM climate
  JOIN car_status ON climate.veh_id = car_status.veh_id
  WHERE on_battery AND heater_w IS NOT NULL AND car_status.status <> 'flagged'
),
running AS (
  SELECT
    *,
    sum(seconds) OVER (PARTITION BY veh_id, heater_reading ORDER BY left_w) AS covered_s,
    sum(seconds) OVER (PARTITION BY veh_id, heater_reading) AS total_s
  FROM readings
  WHERE veh_id IN (SELECT veh_id FROM readings WHERE heater_reading = '900 W exactly')
)
SELECT
  veh_id,
  heater_reading,
  round(sum(seconds) / 60, 1) AS minutes,
  round(min(CASE WHEN covered_s >= 0.50 * total_s THEN left_w END)) AS median_left_w,
  round(100 * sum(CASE WHEN left_w < 900 THEN seconds ELSE 0 END) / sum(seconds), 1)
    AS under_900_pct
FROM running
GROUP BY veh_id, heater_reading
ORDER BY veh_id, heater_reading

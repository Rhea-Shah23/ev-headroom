-- Dataset for a Databricks dashboard: AC power by outside temperature.
--
-- Filters: temp_range, vehicle_type and cars_used are ordinary columns, so add a filter on each
-- field. No :parameters are needed. Give vehicle_type and cars_used one value at a time.
--
-- Percentiles cannot be added or averaged across rows. Plot them as they are.
-- The rules are the same as in notebooks/02_ac_demand.sql, and the results are tested to match it.

WITH climate AS (
  SELECT
    veh_id,
    vehicle_type,
    ac_w,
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
),
-- Rule A: AC cannot draw more than the battery supplies while the car is stopped, engine off.
evidence AS (
  SELECT
    veh_id,
    sum(CASE WHEN on_battery THEN seconds ELSE 0 END) AS tested_s,
    sum(CASE WHEN on_battery AND ac_w > battery_out_w + 500 THEN seconds ELSE 0 END) AS above_s
  FROM climate
  GROUP BY veh_id
),
car_status AS (
  SELECT
    veh_id,
    CASE
      WHEN tested_s < 120 THEN 'not testable'
      WHEN above_s > 0.5 * tested_s THEN 'flagged'
      ELSE 'passed'
    END AS status
  FROM evidence
),
versions AS (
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
),
summary AS (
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
)
SELECT
  *,
  CASE
    WHEN vehicle_type = 'EV' THEN 'Case study of one model, mostly two Leafs. No p99.'
    WHEN p99_w IS NULL THEN 'p99 hidden: fewer than 5 cars or 10 hours'
  END AS note
FROM summary
ORDER BY vehicle_type, temp_range, cars_used

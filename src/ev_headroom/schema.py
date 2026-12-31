"""Column names in the VED weekly CSV files.

Copied from the header line of the files themselves, which is identical in all 54.
The VED README lists slightly different names, for example "Outside Air Temperature[DegC]"
where the files say "OAT[DegC]".
"""

# The VED README says each (VehId, Trip) pair identifies one trip.
TRIP_KEY = ("VehId", "Trip")

DAY_NUM = "DayNum"
TIMESTAMP_MS = "Timestamp(ms)"
ENGINE_RPM = "Engine RPM[RPM]"  # empty for EVs

# Short name used in this project -> column name in the CSV.
# AC power has two columns with different units. Nothing is converted here.
SIGNALS = {
    "outside_temp_c": "OAT[DegC]",
    "ac_power_kw": "Air Conditioning Power[kW]",
    "ac_power_w": "Air Conditioning Power[Watts]",
    "heater_power_w": "Heater Power[Watts]",
    "battery_current_a": "HV Battery Current[A]",
    "battery_voltage_v": "HV Battery Voltage[V]",
    "battery_soc_pct": "HV Battery SOC[%]",
    "speed_kmh": "Vehicle Speed[km/h]",
}

# Every column in file order, including the ones this project does not use.
CSV_COLUMNS = (
    "DayNum",
    "VehId",
    "Trip",
    "Timestamp(ms)",
    "Latitude[deg]",
    "Longitude[deg]",
    "Vehicle Speed[km/h]",
    "MAF[g/sec]",
    "Engine RPM[RPM]",
    "Absolute Load[%]",
    "OAT[DegC]",
    "Fuel Rate[L/hr]",
    "Air Conditioning Power[kW]",
    "Air Conditioning Power[Watts]",
    "Heater Power[Watts]",
    "HV Battery Current[A]",
    "HV Battery SOC[%]",
    "HV Battery Voltage[V]",
    "Short Term Fuel Trim Bank 1[%]",
    "Short Term Fuel Trim Bank 2[%]",
    "Long Term Fuel Trim Bank 1[%]",
    "Long Term Fuel Trim Bank 2[%]",
)

"""Writes db/data/daily_weather.csv from the Open-Meteo Historical Weather API.

Source: https://archive-api.open-meteo.com/v1/archive (free, no key needed)
Location: Babson Park, Wellesley, MA (42.2985 N, 71.2650 W)

Run with: uv run python db/get_weather.py
"""

import csv
from pathlib import Path

import requests

LATITUDE = 42.2985
LONGITUDE = -71.2650
START_DATE = "2025-11-08"
END_DATE = "2026-11-08"

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

response = requests.get(
    "https://archive-api.open-meteo.com/v1/archive",
    params={
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": "temperature_2m_max,precipitation_sum,snowfall_sum",
        "temperature_unit": "fahrenheit",
        "timezone": "America/New_York",
    },
    timeout=30,
)
response.raise_for_status()
daily = response.json()["daily"]

rows = [
    {
        "date": date,
        "high_temp_f": high,
        "precipitation_mm": precip,
        "snowfall_cm": snow,
    }
    for date, high, precip, snow in zip(
        daily["time"],
        daily["temperature_2m_max"],
        daily["precipitation_sum"],
        daily["snowfall_sum"],
    )
]

path = DATA_DIR / "daily_weather.csv"
with open(path, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print(f"wrote {len(rows)} rows to {path}")

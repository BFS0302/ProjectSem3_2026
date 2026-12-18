"""Generate a simulated soil-moisture / ambient sensor record.

The assignment explicitly permits simulated data when real collection is not
feasible.  The simulator produces a physically plausible five-day drying curve
with a diurnal ambient cycle and small measurement noise, written to
../data/raw.csv with four fixed columns: timestamp, moisture, temperature,
humidity.  A fixed seed keeps the run reproducible.
"""

import csv
import math
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw.csv")

INTERVAL_MIN = 30          # minutes between samples
DAYS = 5                   # length of the run
ROWS = int(DAYS * 24 * 60 / INTERVAL_MIN)   # 240 rows
SEED = 20261217


def generate():
    rnd = random.Random(SEED)
    rows = []
    # Start at 00:00; timestamps are strings so the file is human-readable.
    start_hour = 0.0
    for i in range(ROWS):
        t_hours = start_hour + i * INTERVAL_MIN / 60.0
        day_frac = (t_hours % 24) / 24.0

        # Moisture: exponential drying toward a small residual, plus a gentle
        # diurnal modulation and measurement noise.  Drops to ~10% by day 5.
        base = 12.0 + 68.0 * math.exp(-t_hours / 46.0)
        diurnal = 1.4 * math.sin(2 * math.pi * (day_frac - 0.25))
        noise = rnd.gauss(0.0, 0.55)
        moisture = base + diurnal + noise

        # Ambient temperature: diurnal cycle, warmer in the afternoon.
        temp = 22.0 + 5.5 * math.sin(2 * math.pi * (day_frac - 0.42)) + rnd.gauss(0, 0.35)
        # Ambient humidity: anti-correlated with temperature.
        hum = 55.0 - 9.0 * math.sin(2 * math.pi * (day_frac - 0.42)) + rnd.gauss(0, 0.6)

        total_min = int(i * INTERVAL_MIN)
        day, rem = divmod(total_min, 1440)
        hh, mm = divmod(rem, 60)
        ts = f"2026-12-{7 + day:02d} {hh:02d}:{mm:02d}:00"
        rows.append([ts, round(moisture, 3), round(temp, 3), round(hum, 3)])

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "moisture", "temperature", "humidity"])
        w.writerows(rows)
    print(f"WROTE {OUT} ({ROWS} rows)")
    return rows


if __name__ == "__main__":
    generate()

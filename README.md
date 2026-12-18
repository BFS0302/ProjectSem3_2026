# ProjectSem3_2026

**Using Agile with Raspberry Pi and Sensors for Humidity Trend Modeling and Prediction**

Student project for Project Semester 3. This repository contains the complete,
reproducible data pipeline: simulated sensor acquisition, preprocessing,
descriptive analysis, a linear-regression baseline and a lightweight LSTM for a
12-hour soil-moisture forecast, plus the report figures.

> **Data-source note:** the assignment permits simulated data when continuous
> real-world collection is not feasible. `src/generate_data.py` produces a
> reproducible five-day record (240 rows, 30-minute interval, fixed seed). The
> hardware interface is documented in `docs/GIT_AND_SETUP.md` so the same
> pipeline accepts a real probe by changing one configuration value.

## Layout

```
ProjectSem3_2026/
├── src/
│   ├── generate_data.py     # simulated sensor acquisition -> data/raw.csv
│   ├── pipeline.py          # denoise, normalise, stats, ridge + LSTM, metrics
│   └── make_charts.ps1      # Excel COM step that exports figures/*.png
├── data/
│   ├── raw.csv              # generated readings (timestamp, moisture, temp, humidity)
│   ├── series.csv           # raw/denoised/normalised series (chart source)
│   └── forecast.csv         # held-out ground truth and both predictions
├── figures/
│   ├── fig1_denoise.png     # raw vs denoised moisture
│   ├── fig2_normalized.png  # normalised series
│   └── fig3_forecast.png    # forecast vs ground truth
└── docs/
    └── GIT_AND_SETUP.md     # Raspberry Pi wiring + Git upload commands
```

## Reproduce the results

```bash
python src/generate_data.py      # create data/raw.csv
python src/pipeline.py           # run the full analysis; prints MAE/RMSE/R2
powershell -ExecutionPolicy Bypass -File src/make_charts.ps1   # export charts
```

`pipeline.py` uses only the Python standard library, so it runs on a fresh
machine without installing any packages.

## Headline results (12-hour forecast, 43 held-out rows)

| Model | MAE | RMSE | R² |
| --- | --- | --- | --- |
| Linear regression (ridge) | 0.0035 | 0.0043 | 0.9997 |
| Lightweight LSTM (617 params) | 0.0406 | 0.0495 | 0.8400 |

The linear baseline outperforms the small recurrent network on this short
record; the report discusses why and what longer data would change.

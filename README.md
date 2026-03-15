# Apple Health Data Pipeline

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB.svg)](#installation)
[![Outputs](https://img.shields.io/badge/Outputs-Excel%20%7C%20Markdown%20%7C%20HTML-0F766E.svg)](#outputs)
[![Focus](https://img.shields.io/badge/Focus-Half%20Marathon%20Planning-F08B3E.svg)](#overview)

Analyze Apple Health exports to estimate race fitness, evaluate recovery, and generate half marathon training guidance.

## Quick Start

```bash
pip install -r requirements.txt
python src/main.py
```

Expected input:

```text
data/export.xml
```

Main outputs:

- `output/training_dashboard_en_YYYY-MM-DD.html`
- `output/training_dashboard_YYYY-MM-DD.html`
- `output/marathon_report_YYYY-MM-DD.md`
- `output/health_dashboard_YYYYMMDD.xlsx`

## Overview

This project parses Apple Health `export.xml`, extracts sleep, HRV, heart-rate, and running data, and turns it into:

- race predictions for 5K, 10K, half marathon, and marathon
- recovery scoring based on sleep, HRV, resting heart rate, and recent training load
- a half marathon training plan with phased guidance
- Excel, Markdown, and HTML dashboard outputs

The current training target is a half marathon goal of `2:15:00`, and the pipeline produces both Chinese and English dashboards.

## Features

- Parse large Apple Health XML exports
- Extract recent running workouts, sleep, HRV, and resting heart rate
- Estimate VDOT and project race times from recent running performances
- Score recovery using physiology and recent load
- Build a phased half marathon plan: base, build, specific, taper
- Export results as Excel, Markdown, Chinese HTML dashboard, and English HTML dashboard

## Project Structure
```
apple_health_pipeline/
├── README.md
├── requirements.txt
├── config.yaml
├── src/
│   ├── __init__.py
│   ├── parser.py          # Parse Apple Health XML
│   ├── extractor.py       # Extract sleep / HRV / heart rate / running data
│   ├── analyzer.py        # VDOT, race prediction, recovery scoring
│   └── reporter.py        # Generate reports and training plans
├── notebooks/
│   └── exploration.ipynb  # Data exploration
└── output/                # Generated reports and dashboards
```

## Installation

Create a Python environment and install dependencies:

```bash
pip install -r requirements.txt
```

## Data Export

1. Export Apple Health data from your iPhone.
   `Settings -> Health -> Data Access & Devices -> Export All Health Data`
2. Unzip the export into the project `data/` directory.

Example:

```bash
unzip export.zip -d ./data/
```

The pipeline expects:

```text
data/export.xml
```

## Usage

Run the full pipeline:

```bash
python src/main.py
```

You can also pass custom paths:

```bash
python src/main.py \
  --data /path/to/export.xml \
  --output /path/to/output \
  --days 90
```

Useful flags:

- `--data` path to Apple Health `export.xml`
- `--output` directory for generated files
- `--days` recent-day window for analysis

## Outputs

The pipeline generates:

- `output/health_dashboard_YYYYMMDD.xlsx`
  Structured workbook with daily summaries, runs, predictions, and recovery.
- `output/marathon_report_YYYY-MM-DD.md`
  Markdown summary with race projections and training guidance.
- `output/training_dashboard_YYYY-MM-DD.html`
  Chinese HTML dashboard.
- `output/training_dashboard_en_YYYY-MM-DD.html`
  English HTML dashboard.

## Screens and Reports

- **English dashboard**
  Best for sharing, reviewing trends, and reading training recommendations quickly.
- **Chinese dashboard**
  Mirrors the same core analysis with Chinese labels and phrasing.
- **Markdown report**
  Good for versioning, note-taking, or pasting into docs.
- **Excel workbook**
  Best for raw inspection and manual analysis.

## Example Output Areas

The dashboards and report currently include:

- current VDOT and projected race times
- half marathon prediction confidence
- recovery score and trend cards
- sleep, HRV, resting heart rate, and run-distance trends
- weekly training structure
- phased half marathon cycle outline
- coach notes and pacing references

## Data Fields

| Category | Fields |
|------|------|
| Sleep | Sleep duration, deep/core/REM sleep, sleep efficiency |
| HRV | Nighttime average HRV, HRV trend |
| Heart Rate | Resting heart rate, heart-rate trends |
| Running | Distance, pace, run duration, recent volume |

## Analysis Logic

- **VDOT Calculator**: Estimates performance level from recent runs
- **Race Prediction**: Projects 5K, 10K, half marathon, and marathon times from recent running data
- **Recovery Score**: Combines HRV trend, sleep quality, resting heart rate, and recent training load
- **Training Load**: Summarizes recent running volume to support recovery analysis and planning
- **Half Marathon Plan**: Builds a weekly plan and a phased training cycle around a target half marathon goal

## Notes

- Apple Health sleep exports vary by iOS version. The extractor includes compatibility logic for both numeric and string-based sleep-stage encodings.
- Large `export.xml` files can take noticeable time to parse.
- Race predictions are strongest when recent data includes enough medium-long runs and long-run support.

## Future Improvements

- Add a 10-12 week week-by-week half marathon plan
- Improve English-native wording in all generated content
- Add interactive filtering or a live web app layer
- Support configurable goal race times from the command line
- Add test coverage for edge cases in sleep parsing and date windows

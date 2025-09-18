"""Small standalone visualization project script.

Places output files under the same `python/` folder:
- synthetic_tides.csv
- synthetic_tides.png

Usage:
    python python/visualization_project.py

The script is intentionally dependency-light but expects pandas and matplotlib to be available
in the environment used to run it.
"""
from __future__ import annotations

import os
from pathlib import Path
import numpy as np

try:
    import pandas as pd
except Exception:
    pd = None

import matplotlib.pyplot as plt

OUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUT_DIR / "synthetic_tides.csv"
PNG_PATH = OUT_DIR / "synthetic_tides.png"


def generate_synthetic_tides(periods: int = 200, freq_hours: int = 6):
    """Generate a pandas DataFrame with a datetime index and synthetic tide heights.

    Returns a DataFrame with columns: ['height'] and a DatetimeIndex.
    """
    if pd is None:
        raise RuntimeError("pandas is required to generate synthetic tides; please install pandas")

    rng = pd.date_range(end=pd.Timestamp.today().normalize(), periods=periods, freq=f"{freq_hours}H")
    t = np.arange(len(rng))
    data = 1.5 * np.sin(2 * np.pi * t / 24) + 0.6 * np.sin(2 * np.pi * t / 12.4) + 0.2 * np.random.randn(len(t))
    df = pd.DataFrame({"height": data}, index=rng)
    return df


def save_csv(df: "pd.DataFrame", path: Path = CSV_PATH):
    df.to_csv(path, index_label="time")
    print(f"Wrote CSV to {path}")


def plot_and_save(df: "pd.DataFrame", path: Path = PNG_PATH):
    fig, ax = plt.subplots(figsize=(10, 3))
    ax.plot(df.index, df['height'], color='tab:blue', linewidth=1)
    ax.set_title('Synthetic Tidal Heights')
    ax.set_xlabel('time')
    ax.set_ylabel('meters')
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path)
    print(f"Saved plot to {path}")


def main():
    df = generate_synthetic_tides()
    save_csv(df)
    plot_and_save(df)


if __name__ == '__main__':
    main()

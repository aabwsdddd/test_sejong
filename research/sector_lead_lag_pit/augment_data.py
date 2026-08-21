from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

ROOT = Path("research/sector_lead_lag_pit")
DATA = ROOT / "data_csv"
DATA.mkdir(parents=True, exist_ok=True)

GICS_URL = "https://raw.githubusercontent.com/arielNacamulli/pitindex/c3d5d4961076a59041b3e1de90fe5ea052f61bb4/pitindex/data/sp500_current.csv"


def main() -> None:
    response = requests.get(GICS_URL, timeout=120, headers={"User-Agent": "sector-lead-lag-pit/1.0"})
    response.raise_for_status()
    (DATA / "sp500_gics_current.csv").write_bytes(response.content)
    gics = pd.read_csv(DATA / "sp500_gics_current.csv", dtype={"cik": str})
    print(f"GICS rows={len(gics):,}, sectors={gics['gics_sector'].nunique()}")

    benchmark = yf.download(
        ["SPY", "IWM"],
        start="2021-08-20",
        end="2026-08-22",
        auto_adjust=True,
        actions=False,
        progress=False,
        group_by="column",
        threads=True,
    )
    if benchmark.empty:
        raise RuntimeError("Benchmark download returned no rows")
    close = benchmark["Close"].copy() if isinstance(benchmark.columns, pd.MultiIndex) else benchmark[["Close"]].rename(columns={"Close": "SPY"})
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close.index.name = "date"
    close.to_csv(DATA / "benchmarks_spy_iwm.csv.gz", compression={"method": "gzip", "compresslevel": 6, "mtime": 0})
    print(f"Benchmark rows={len(close):,}, columns={list(close.columns)}")


if __name__ == "__main__":
    main()

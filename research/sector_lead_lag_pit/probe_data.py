from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

BASE = "https://data.valuein.biz/v1/sample"
TABLES = ["entity", "security", "references", "index_membership", "stock_price_daily"]
ROOT = Path("research/sector_lead_lag_pit")
DATA = ROOT / "data"
CSV_DATA = ROOT / "data_csv"
OUT = ROOT / "outputs"


def download(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=(30, 900), headers={"User-Agent": "pit-backtest-probe/1.0"}) as response:
        response.raise_for_status()
        with path.open("wb") as handle:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    handle.write(chunk)


def json_value(value):
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    CSV_DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    result: dict[str, object] = {}

    manifest_response = requests.get(f"{BASE}/manifest", timeout=120, headers={"User-Agent": "pit-backtest-probe/1.0"})
    manifest_response.raise_for_status()
    result["manifest"] = manifest_response.json()

    for table in TABLES:
        path = DATA / f"{table}.parquet"
        download(f"{BASE}/{table}", path)
        frame = pd.read_parquet(path)
        csv_path = CSV_DATA / f"{table}.csv.gz"
        frame.to_csv(csv_path, index=False, compression={"method": "gzip", "compresslevel": 6, "mtime": 0})
        date_ranges = {}
        for column in frame.columns:
            lower = column.lower()
            if "date" in lower or lower.endswith("_at") or lower in {"valid_from", "valid_to"}:
                parsed = pd.to_datetime(frame[column], errors="coerce", utc=True)
                if parsed.notna().any():
                    date_ranges[column] = {
                        "min": parsed.min().isoformat(),
                        "max": parsed.max().isoformat(),
                    }
        result[table] = {
            "parquet_path": str(path),
            "parquet_bytes": path.stat().st_size,
            "csv_path": str(csv_path),
            "csv_bytes": csv_path.stat().st_size,
            "rows": len(frame),
            "columns": [{"name": str(column), "dtype": str(frame[column].dtype)} for column in frame.columns],
            "non_null": {str(column): int(frame[column].notna().sum()) for column in frame.columns},
            "date_ranges": date_ranges,
            "head": [
                {str(key): json_value(value) for key, value in row.items()}
                for row in frame.head(5).to_dict("records")
            ],
            "unique_index_names": sorted(frame["index_name"].dropna().astype(str).unique().tolist())
            if "index_name" in frame.columns
            else None,
        }
        print(f"{table}: rows={len(frame):,}, parquet={path.stat().st_size:,}, csv.gz={csv_path.stat().st_size:,}")
        print(frame.dtypes)
        print(frame.head(3).to_string(index=False))

    output = OUT / "data_probe.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()

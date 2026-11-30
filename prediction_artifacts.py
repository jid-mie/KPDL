"""Check that downstream comparisons use predictions from the current split files."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


KEYS = ["StockCode", "Date"]


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prediction_artifact(path: Path, split_dir: Path) -> dict:
    return {
        "sha256": file_hash(path),
        "split_sha256": {
            split: file_hash(split_dir / f"{split}.parquet")
            for split in ("train", "val", "test")
        },
    }


def read_aligned_predictions(
    path: Path, report_path: Path, split_dir: Path, expected: pd.DataFrame,
    prediction_column: str, producer: str,
) -> tuple[pd.DataFrame, dict]:
    error = f"Invalid or stale predictions in {path.name}. Run {producer} again."
    if not path.is_file() or not report_path.is_file():
        raise FileNotFoundError(error)
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("prediction_artifact") != prediction_artifact(path, split_dir):
        raise ValueError(error)

    columns = ["DailyDemand", prediction_column]
    predictions = pd.read_parquet(path, columns=KEYS + columns).set_index(KEYS)
    expected_demand = expected.set_index(KEYS)["DailyDemand"]
    if not predictions.index.is_unique or not expected_demand.index.is_unique:
        raise ValueError(f"{error} Duplicate product/date keys.")
    if len(predictions) != len(expected_demand) or not expected_demand.index.isin(predictions.index).all():
        raise ValueError(f"{error} Product/date coverage differs from the test split.")
    aligned = predictions.reindex(expected_demand.index)
    if not np.array_equal(aligned["DailyDemand"].to_numpy(), expected_demand.to_numpy()):
        raise ValueError(f"{error} Actual demand differs from the test split.")
    values = aligned[prediction_column].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError(f"{error} Forecasts must be finite and nonnegative.")
    return aligned.reset_index(), report

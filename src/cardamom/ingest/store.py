"""Read immutable Parquet batches and publish a new batch atomically."""

from pathlib import Path
from uuid import uuid4

import pandas as pd

from .listing import REPAIRS_COLUMN
from .parse import COLUMNS

STORE_COLUMNS = [*COLUMNS, REPAIRS_COLUMN]


def read_store(path: Path) -> pd.DataFrame:
    batches = sorted(path.glob("*.parquet"))
    if not batches:
        return pd.DataFrame(columns=STORE_COLUMNS)
    return pd.concat(
        [
            pd.read_parquet(batch, engine="pyarrow", columns=STORE_COLUMNS)
            for batch in batches
        ],
        ignore_index=True,
    )


def row_keys(rows: pd.DataFrame):
    """Give missing numeric values a comparable key across pandas/Parquet."""
    for row in rows[COLUMNS].itertuples(index=False, name=None):
        yield tuple(None if pd.isna(value) else value for value in row)


def append_batch(path: Path, seed: pd.DataFrame, rows: pd.DataFrame) -> int:
    """Recheck keys under the writer lock and publish only a complete Parquet file."""
    import fcntl

    if rows.empty:
        return 0
    path.mkdir(parents=True, exist_ok=True)
    with (path / ".append.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        known = set(row_keys(seed)) | set(row_keys(read_store(path)))
        additions = []
        for index, key in enumerate(row_keys(rows)):
            if key not in known:
                additions.append(index)
                known.add(key)
        if not additions:
            return 0
        batch = path / f"{uuid4().hex}.parquet"
        pending = batch.with_suffix(".tmp")
        try:
            rows.iloc[additions].to_parquet(pending, engine="pyarrow", index=False)
            pending.replace(batch)
        finally:
            pending.unlink(missing_ok=True)
        return len(additions)

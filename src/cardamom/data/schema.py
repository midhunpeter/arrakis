"""Validate the auction and weekly data contracts without coercion."""

import numpy as np
import pandas as pd
import pandera.pandas as pa
from pandas.api.types import (
    is_bool_dtype,
    is_complex_dtype,
    is_datetime64_any_dtype,
    is_numeric_dtype,
)


def _is_real_numeric(values: pd.Series) -> bool:
    dtype = values.dtype
    return is_numeric_dtype(dtype) and not (
        is_bool_dtype(dtype) or is_complex_dtype(dtype)
    )


def _numeric_column(*checks: pa.Check, nullable: bool = True) -> pa.Column:
    return pa.Column(
        checks=[
            pa.Check(_is_real_numeric, error="expected a real numeric column"),
            pa.Check(np.isfinite, error="expected finite numbers"),
            *checks,
        ],
        nullable=nullable,
    )


def _auction_columns() -> dict[str, pa.Column]:
    return {
        "date": pa.Column(
            checks=pa.Check(
                lambda values: is_datetime64_any_dtype(values.dtype),
                error="expected an auction datetime",
            )
        ),
        "auctioneer": pa.Column(str),
        "lots": _numeric_column(pa.Check.ge(0)),
        "qty_arrived": _numeric_column(pa.Check.ge(0)),
        "qty_sold": _numeric_column(pa.Check.ge(0)),
        "price_max": _numeric_column(),
        "price_min": _numeric_column(),
        "price_avg": _numeric_column(),
    }


def _valid_prices_are_positive(frame: pd.DataFrame) -> pd.Series:
    valid = frame["valid"]
    return ~valid | frame["price_avg"].gt(0).fillna(False)


def _is_sunday_grid(values: pd.Series) -> bool:
    if values.empty or not is_datetime64_any_dtype(values.dtype):
        return False
    dates = pd.DatetimeIndex(values)
    return bool(
        (dates.day_of_week == 6).all()
        and ((dates[1:] - dates[:-1]) == pd.Timedelta(weeks=1)).all()
    )


RAW_AUCTIONS = pa.DataFrameSchema(_auction_columns(), name="raw parsed auctions")

CLEAN_AUCTIONS = pa.DataFrameSchema(
    {
        **_auction_columns(),
        "auctioneer_raw": pa.Column(str),
        "valid": pa.Column(bool),
        "weight": _numeric_column(pa.Check.ge(0), nullable=False),
        "qty_inconsistent": pa.Column(bool),
    },
    checks=pa.Check(
        _valid_prices_are_positive,
        ignore_na=False,
        error="valid auctions must have a positive price_avg",
    ),
    name="clean auctions",
)

WEEKLY_SERIES = pa.DataFrameSchema(
    {
        "price": _numeric_column(pa.Check.gt(0), nullable=False),
        "price_max": _numeric_column(),
        "price_min": _numeric_column(),
        "qty_arrived": _numeric_column(pa.Check.ge(0)),
        "qty_sold": _numeric_column(pa.Check.ge(0)),
        "n_auctions": pa.Column(int, checks=pa.Check.ge(0)),
        "imputed": pa.Column(bool),
    },
    index=pa.Index(
        checks=pa.Check(
            _is_sunday_grid, error="expected consecutive Sunday week endings"
        ),
        name="week_end",
        unique=True,
    ),
    name="weekly series",
)

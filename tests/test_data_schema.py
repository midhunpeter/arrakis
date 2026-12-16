import pandas as pd
import pytest
from pandera.errors import SchemaError

from cardamom.data import clean_auctions, weekly_series
from cardamom.data.schema import CLEAN_AUCTIONS, RAW_AUCTIONS, WEEKLY_SERIES
from tests.helpers import auction_rows


@pytest.fixture
def raw():
    return auction_rows(
        [
            ("2026-01-05", "A", 1, 100, 90, 1100, None, 1000),
            ("2026-01-18", "A", 1, 100, 90, 1400, 1200, 1300),
        ]
    )


@pytest.fixture
def weekly(raw):
    return weekly_series(clean_auctions(raw), start="2026-01-05")


def test_schemas_accept_parsed_clean_and_weekly_frames(raw, weekly):
    clean = clean_auctions(raw)
    for schema, frame in [
        (RAW_AUCTIONS, raw),
        (CLEAN_AUCTIONS, clean),
        (WEEKLY_SERIES, weekly),
    ]:
        pd.testing.assert_frame_equal(schema.validate(frame), frame)


@pytest.mark.parametrize(
    ("column", "value"),
    [("date", "2026-01-05"), ("qty_sold", "90"), ("lots", -1), ("qty_arrived", -1)],
)
def test_raw_schema_rejects_wrong_types_and_negative_quantities(raw, column, value):
    with pytest.raises(SchemaError):
        RAW_AUCTIONS.validate(raw.assign(**{column: value}))


@pytest.mark.parametrize("bad_price", [0, -1, float("nan")])
def test_clean_schema_requires_positive_price_for_valid_auctions(raw, bad_price):
    clean = clean_auctions(raw)
    # The first row has a null minimum price. That must not hide its bad average.
    clean.loc[0, "price_avg"] = bad_price
    with pytest.raises(
        SchemaError, match="valid auctions must have a positive price_avg"
    ):
        CLEAN_AUCTIONS.validate(clean)
    CLEAN_AUCTIONS.validate(clean.assign(valid=False))


def test_clean_schema_rejects_bad_weight_and_flag(raw):
    clean = clean_auctions(raw)
    with pytest.raises(SchemaError):
        CLEAN_AUCTIONS.validate(clean.assign(weight=-1))
    with pytest.raises(SchemaError):
        CLEAN_AUCTIONS.validate(clean.assign(qty_inconsistent="false"))


@pytest.mark.parametrize("index_error", ["weekday", "gap", "duplicate", "unsorted"])
def test_weekly_schema_rejects_invalid_index(weekly, index_error):
    if index_error == "weekday":
        weekly.index += pd.Timedelta(days=1)
    elif index_error == "gap":
        weekly.index += pd.to_timedelta([0, 7], unit="D")
    elif index_error == "duplicate":
        weekly.index = weekly.index[[0, 0]]
    else:
        weekly = weekly.iloc[::-1]
    with pytest.raises(SchemaError):
        WEEKLY_SERIES.validate(weekly)


def test_weekly_schema_rejects_nonboolean_imputed_flag(weekly):
    with pytest.raises(SchemaError):
        WEEKLY_SERIES.validate(weekly.assign(imputed=0))

"""Auctioneer price comparisons, volume shares, and recorded activity."""

import pandas as pd

IDENTITY = ["auctioneer_raw", "auctioneer"]


def _valid_sales(auctions: pd.DataFrame) -> pd.DataFrame:
    return auctions.loc[auctions["valid"] & auctions["weight"].gt(0)]


def auctioneer_premiums(auctions: pd.DataFrame) -> pd.DataFrame:
    """Average each auctioneer's daily percentage premium on market days with three or more sellers."""
    sales = _valid_sales(auctions)
    eligible = sales.groupby("date")["auctioneer_raw"].transform("nunique").ge(3)
    sales = sales.loc[eligible].assign(
        weighted_price=lambda rows: rows["weight"] * rows["price_avg"]
    )

    daily = sales.groupby(["date", *IDENTITY])[["weighted_price", "weight"]].sum()
    market = daily.groupby(level="date")[["weighted_price", "weight"]].sum()
    market_price = market["weighted_price"].div(market["weight"])
    daily_price = daily["weighted_price"].div(daily["weight"])
    premium = daily_price.div(market_price, level="date").sub(1).mul(100)
    averages = premium.groupby(level=IDENTITY).agg(
        premium_pct="mean", eligible_days="size"
    )

    result = auctions[IDENTITY].drop_duplicates().join(averages, on=IDENTITY)
    result["eligible_days"] = result["eligible_days"].fillna(0).astype(int)
    return result.sort_values("premium_pct", ascending=False).reset_index(drop=True)


def auctioneer_volume_shares(auctions: pd.DataFrame) -> pd.DataFrame:
    """Share of capped sold quantity by calendar year, with zeroes for inactive sellers."""
    sales = _valid_sales(auctions)
    volumes = sales.groupby([sales["date"].dt.year.rename("year"), *IDENTITY])[
        "weight"
    ].sum()
    by_year = volumes.unstack(IDENTITY, fill_value=0)
    shares = by_year.div(by_year.sum(axis=1), axis=0).mul(100)
    return shares.stack(IDENTITY).rename("share_pct").reset_index()


def auctioneer_activity(auctions: pd.DataFrame) -> pd.DataFrame:
    """Return the first and last recorded auction dates for each auctioneer."""
    return (
        auctions.groupby(IDENTITY)["date"]
        .agg(first_date="min", last_date="max")
        .reset_index()
        .sort_values(["first_date", "auctioneer"])
    )

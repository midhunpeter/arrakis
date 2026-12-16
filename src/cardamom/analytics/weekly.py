"""Shared treatment of observed prices on the published weekly grid."""

import pandas as pd


def observed_prices(weekly: pd.DataFrame) -> pd.Series:
    return weekly["price"].where(~weekly["imputed"] & weekly["price"].gt(0))

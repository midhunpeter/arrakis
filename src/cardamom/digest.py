"""Preview the weekly digest and market alerts from dashboard artifacts."""

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from pandera.errors import SchemaError

from . import config
from .analytics.alerts import market_alerts
from .analytics.forecast import select_forecast
from .analytics.market import CHANGE_WEEKS
from .analytics.weekly import observed_prices
from .dashboard_data import load_forecast_data
from .data.schema import WEEKLY_SERIES
from .eval.manifest import WEEKLY_ISSUE


def _fresh_cutoff(meta, now):
    if now.utcoffset() is None:
        raise ValueError("The preview clock must include a timezone")
    if not meta.get("run_id") or meta.get("status") != "complete":
        raise ValueError("A completed dashboard run with a run ID is required")

    local_zone = ZoneInfo(WEEKLY_ISSUE["timezone"])
    today = now.astimezone(local_zone).date()
    cutoff = pd.Timestamp(today - timedelta(days=today.weekday() + 1))
    if pd.Timestamp(meta["data_through"]) != cutoff:
        raise ValueError(
            f"Expected closed week {cutoff.date()}, found {meta['data_through']}"
        )
    generated = datetime.fromisoformat(meta["generated_at"])
    close = (cutoff + pd.Timedelta(days=1)).tz_localize(local_zone)
    if generated.utcoffset() is None or not close <= generated <= now:
        raise ValueError(
            "Snapshot generation must fall between the cutoff close and preview time"
        )
    return cutoff


def _new_previews(state, cutoff, alerts):
    if not alerts:
        return ()
    directory = state / "market-alert-previews"
    directory.mkdir(parents=True, exist_ok=True)
    previews = []
    for rule, message in alerts.items():
        marker = directory / f"{cutoff.date()}-{rule}"
        try:
            marker.touch(exist_ok=False)
        except FileExistsError:
            continue
        previews.append(f"[DRY RUN] {cutoff.date()} · {message}")
    return tuple(previews)


def preview(
    state: Path, *, now: datetime, horizon: int = 4
) -> tuple[str, tuple[str, ...]]:
    """Return the artifact digest and any new local alert previews."""
    if not 1 <= horizon <= config.HORIZON:
        raise ValueError(f"Horizon must be between 1 and {config.HORIZON} weeks")
    weekly, meta, forecast, comparison = load_forecast_data()
    cutoff = _fresh_cutoff(meta, now)
    WEEKLY_SERIES.validate(weekly)
    latest = weekly.loc[cutoff]
    if (
        latest.n_auctions <= 0
        or pd.isna(latest.qty_arrived)
        or pd.isna(latest.qty_sold)
    ):
        raise ValueError("Latest observed week is missing auction or supply data")

    model, path = select_forecast(forecast, comparison, horizon)
    point = path.iloc[-1]
    score = comparison.loc[comparison.model.eq(model) & comparison.h.eq(horizon)].iloc[
        0
    ]
    band_available = pd.notna(point.price_lo) and pd.notna(point.price_hi)
    if band_available and not 0 < point.price_lo <= point.price_hi:
        raise ValueError("Selected forecast has invalid historical bounds")

    prices = observed_prices(weekly)
    changes = []
    for weeks in CHANGE_WEEKS:
        prior = prices.get(cutoff - pd.Timedelta(weeks=weeks), float("nan"))
        change = (
            f"{latest.price / prior - 1:+.2%}" if pd.notna(prior) else "unavailable"
        )
        changes.append(f"{weeks}w {change}")

    coverage = []
    outside = []
    coverage_complete = True
    for window in config.BACKTEST_WINDOWS:
        value, count = score[f"coverage_80_{window}"], score[f"interval_n_{window}"]
        if pd.notna(value) and 0 <= value <= 1 and pd.notna(count) and count > 0:
            coverage.append(f"{window} {value:.1%} ({int(count)} forecasts with bands)")
            if not 0.75 <= value <= 0.85:
                outside.append(window)
        else:
            coverage.append(f"{window} unavailable")
            coverage_complete = False

    badge = (
        "no demonstrated edge" if model == "naive" else f"{model} · model beats naive"
    )
    band = (
        f"₹{point.price_lo:,.2f}–₹{point.price_hi:,.2f}/kg (nominal {meta['nominal_coverage']:.0%})"
        if band_available
        else "unavailable"
    )
    lines = [
        "# Weekly small-cardamom digest",
        "",
        f"**Cutoff** {cutoff.date()} · **Run** `{meta['run_id']}`",
        "",
        f"- **Observed price** ₹{latest.price:,.2f}/kg",
        f"- **Price changes** {', '.join(changes)}",
        f"- **Supply** {latest.qty_arrived:,.0f} kg arrived, {latest.qty_sold:,.0f} kg sold",
        f"- **Horizon** {horizon}w ending {point.week_end.date()}",
        f"- **Selected forecast** {model} · ₹{point.price_point:,.2f}/kg",
        f"- **Status** `{badge}`",
        f"- **Historical risk range** {band}",
        f"- **Observed coverage** {' · '.join(coverage)}",
        "",
        "Historical coverage describes past forecast errors. Future prices can fall outside the range.",
    ]
    if outside:
        lines.append(
            f"Observed coverage falls outside 75–85% for {', '.join(outside)}."
        )
    if not (band_available and coverage_complete):
        lines.append(
            "Market alerts suppressed because range or coverage evidence is incomplete."
        )
        return "\n".join(lines), ()
    return "\n".join(lines), _new_previews(state, cutoff, market_alerts(weekly, cutoff))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state", type=Path, required=True, help="Private rehearsal directory"
    )
    parser.add_argument(
        "--horizon", type=int, default=4, choices=range(1, config.HORIZON + 1)
    )
    parser.add_argument(
        "--now", type=datetime.fromisoformat, help="Fixed timestamp with offset"
    )
    args = parser.parse_args()
    try:
        digest, alerts = preview(
            args.state, now=args.now or datetime.now(timezone.utc), horizon=args.horizon
        )
    except (OSError, ValueError, TypeError, KeyError, SchemaError) as error:
        parser.exit(
            1, f"[DRY RUN] Weekly digest failed. Market alerts suppressed. {error}\n"
        )
    print(digest)
    for alert in alerts:
        print(alert, file=sys.stderr)


if __name__ == "__main__":
    main()

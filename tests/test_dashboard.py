import json
from datetime import timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from cardamom import config

APP = config.ROOT / "app"


@pytest.mark.parametrize(
    "path",
    [APP / "dashboard.py", *sorted((APP / "pages").glob("*.py"))],
    ids=lambda path: path.name,
)
def test_dashboard_pages_load(path: Path):
    app = AppTest.from_file(str(APP / "dashboard.py")).run()
    if path != APP / "dashboard.py":
        app.switch_page(str(path.relative_to(APP))).run()

    assert not app.exception
    assert not app.error
    title, charts, tables = {
        "dashboard.py": ("Market overview", 1, 0),
        "market_overview.py": ("Market overview", 1, 0),
        "forecast.py": ("Forecast", 1, 1),
        "seasonality.py": ("Seasonality", 3, 0),
        "volatility.py": ("Volatility", 1, 2),
        "supply_vs_price.py": ("Supply vs price", 4, 0),
        "auctioneers.py": ("Auctioneers", 2, 1),
        "data_quality.py": ("Data quality", 0, 2),
    }[path.name]
    assert app.title[0].value == title
    assert len(app.get("plotly_chart")) == charts
    assert len(app.dataframe) == tables
    if title == "Market overview":
        assert len(app.metric) == 9
    metadata = "forecast_page.json" if title == "Forecast" else "meta.json"
    meta = json.loads((config.ARTIFACT_DIR / metadata).read_text(encoding="utf-8"))
    assert f"Data through {meta['data_through']}" in [
        caption.value for caption in app.sidebar.caption
    ]
    assert f"Generated {meta['generated_at']}" in [
        caption.value for caption in app.sidebar.caption
    ]


def test_price_scale_toggle_changes_rendered_plotly_axis():
    app = AppTest.from_file(str(APP / "dashboard.py")).run()
    assert (
        json.loads(app.get("plotly_chart")[0].proto.spec)["layout"]["yaxis"]["type"]
        == "linear"
    )

    app.radio[0].set_value("Log").run()

    assert not app.exception
    assert (
        json.loads(app.get("plotly_chart")[0].proto.spec)["layout"]["yaxis"]["type"]
        == "log"
    )


def test_date_slider_filters_the_chart_and_preserves_latest_kpis():
    app = AppTest.from_file(str(APP / "dashboard.py")).run()
    original_metrics = [metric.value for metric in app.metric]
    _, end = app.slider[0].value
    start = end - timedelta(weeks=4)

    app.slider[0].set_value((start, end)).run()

    assert not app.exception
    chart = json.loads(app.get("plotly_chart")[0].proto.spec)
    weekly_price = next(
        trace for trace in chart["data"] if trace.get("name") == "Weekly price"
    )
    assert len(weekly_price["x"]) == 5
    assert weekly_price["x"][0][:10] == start.isoformat()
    assert weekly_price["x"][-1][:10] == end.isoformat()
    assert [metric.value for metric in app.metric] == original_metrics


def test_quality_report_filters_repairs_without_changing_report_totals():
    app = AppTest.from_file(str(APP / "dashboard.py")).run()
    app.switch_page("pages/data_quality.py").run()
    totals = [metric.value for metric in app.metric]
    app.selectbox[0].set_value("repairs").run()
    all_repairs = app.dataframe[0].value
    imputed = app.dataframe[1].value

    app.selectbox[1].set_value("price_max").run()

    assert not app.exception
    assert not app.error
    assert (
        app.dataframe[0].value["field"].tolist()
        == all_repairs.loc[all_repairs["field"].eq("price_max"), "field"].tolist()
    )
    assert (
        [metric.value for metric in app.metric]
        == totals
        == [str(len(all_repairs)), str(len(imputed))]
    )

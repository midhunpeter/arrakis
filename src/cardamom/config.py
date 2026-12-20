"""Central configuration. Edit here, not in the modules."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_FILE = (
    ROOT / "data" / "raw" / "spicesboard_export.datauri.txt"
)  # canonical, immutable input
RAW_STORE_DIR = RAW_FILE.parent / "store"
PROCESSED_DIR = ROOT / "data" / "processed"
ARTIFACT_DIR = ROOT / "artifacts"
RESULTS_DIR = ROOT / "results"
CHRONOS_MODEL_PATH = ROOT / "models_cache" / "chronos-bolt-small"

# Weekly series (weeks end on Sunday). Before this date the source has
# 3-5 month holes (Nov-2014 .. Sep-2015), so the modelling series starts here.
SERIES_START = "2015-10-05"
WEEK_FREQ = "W-SUN"

# Forecasting
HORIZON = 12  # weeks ahead
BACKTEST_WEEKS = 156  # evaluate on the last ~3 years
BACKTEST_WINDOWS = {
    "recent_3y": {"n_weeks": BACKTEST_WEEKS},
    "since_2020": {"start_at": "2020-01-01"},
}
LEGACY = False
BACKTEST_STEP = 4  # re-fit every N weeks (smaller = slower, more samples)
MIN_TRAIN_WEEKS = 150  # never fit on less than this
INTERVAL = (0.10, 0.90)  # 80% prediction interval
DEFAULT_MODELS = ["naive", "drift", "ridge", "gbm", "ensemble"]
EVALUATION_BASELINES = ("seasonal_naive", "momentum")

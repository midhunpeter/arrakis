import os

import numpy as np
import pandas as pd
import pytest

from cardamom import config
from cardamom.eval.backtest import rolling_backtest
from cardamom.models.foundation import Chronos
from tests.helpers import synthetic_weekly


def test_chronos_path_resolves_from_repo_root(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    expected = config.ROOT / "models_cache" / "chronos-bolt-small"
    assert config.CHRONOS_MODEL_PATH == expected
    assert Chronos().model_path == expected.resolve()
    assert Chronos("models_cache/chronos-bolt-small").model_path == expected.resolve()


def test_mocked_chronos_load_uses_local_offline_api(monkeypatch, tmp_path):
    torch = pytest.importorskip("torch")
    chronos_package = pytest.importorskip("chronos")
    fake_pipeline = object()
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)

    def load(path, *, device_map, dtype, local_files_only):
        assert path == str(tmp_path.resolve())
        assert os.environ["HF_HUB_OFFLINE"] == "1"
        assert device_map == "cpu"
        assert dtype == torch.float32
        assert local_files_only
        return fake_pipeline

    monkeypatch.setattr(chronos_package.BaseChronosPipeline, "from_pretrained", load)
    adapter = Chronos(tmp_path)
    adapter._load()
    assert adapter._pipe is fake_pipeline


def test_mocked_chronos_paths_and_walk_forward_context():
    torch = pytest.importorskip("torch")
    weekly = synthetic_weekly(9)
    model = Chronos()
    inputs_seen = []

    class MockPipeline:
        def predict_quantiles(self, *, inputs, prediction_length, quantile_levels):
            assert quantile_levels == [0.1, 0.5, 0.9]
            assert inputs.ndim == 1
            inputs_seen.append(inputs.numpy().copy())
            path = inputs[-1] + torch.tensor([[-0.1, 0.0, 0.1]])
            return path.repeat(1, prediction_length, 1), None

    model._pipe = MockPipeline()
    history = weekly.iloc[:5]
    median = model.predict_path(history, horizon=2)
    quantiles = model.predict_quantile_paths(history, horizon=2)
    assert median.shape == (2,)
    assert quantiles.shape == (2, 3)
    np.testing.assert_array_equal(median, quantiles[:, 1])
    np.testing.assert_allclose(quantiles, [[-0.1, 0.0, 0.1]] * 2, atol=1e-6)
    for context in inputs_seen:
        assert len(context) == len(history)
        np.testing.assert_allclose(context, np.log(history["price"]))

    cutoff = weekly.index[4]
    changed = weekly.copy()
    changed.loc[weekly.index > cutoff, "price"] *= 100
    kwargs = {"horizon": 2, "min_train": 3, "step": 1, "native_quantiles": True}
    inputs_seen.clear()
    original = rolling_backtest(weekly, [model], **kwargs)
    for length, context in enumerate(inputs_seen, start=4):
        assert len(context) == length
        np.testing.assert_allclose(context, np.log(weekly["price"].iloc[:length]))

    altered = rolling_backtest(changed, [model], **kwargs)
    early = original["origin"].le(cutoff)
    columns = ["pred_change", "q10", "q50", "q90"]
    assert early.any()
    pd.testing.assert_frame_equal(
        original.loc[early, columns], altered.loc[early, columns]
    )
    np.testing.assert_array_equal(original["pred_change"], original["q50"])

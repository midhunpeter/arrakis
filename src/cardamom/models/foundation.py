"""Optional pretrained Chronos-Bolt adapter."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config
from .base import Forecaster


class Chronos(Forecaster):
    """Zero-shot log-price forecasts from a local Chronos-Bolt checkpoint."""

    name = "chronos"

    def __init__(self, model_path: str | Path | None = None, device: str = "cpu"):
        path = config.CHRONOS_MODEL_PATH if model_path is None else Path(model_path)
        self.model_path = (config.ROOT / path).resolve()
        self.device = device
        self._pipe = None

    def _load(self) -> None:
        if not self.model_path.is_dir():
            raise FileNotFoundError(
                f"Local Chronos checkpoint not found: {self.model_path}"
            )
        os.environ["HF_HUB_OFFLINE"] = "1"
        import torch
        from chronos import BaseChronosPipeline

        self._pipe = BaseChronosPipeline.from_pretrained(
            str(self.model_path),
            device_map=self.device,
            dtype=torch.float32,
            local_files_only=True,
        )

    def predict_path(self, weekly: pd.DataFrame, horizon: int) -> np.ndarray:
        return self.predict_quantile_paths(weekly, horizon)[:, 1]

    def predict_quantile_paths(self, weekly: pd.DataFrame, horizon: int) -> np.ndarray:
        """Return the 10th, 50th, and 90th percentile paths in cumulative log changes."""
        if horizon < 1:
            raise ValueError("horizon must be positive")
        prices = weekly["price"].to_numpy(dtype=float)
        if not len(prices) or not np.isfinite(prices).all() or (prices <= 0).any():
            raise ValueError(
                "Chronos requires a nonempty history of finite positive prices"
            )
        if self._pipe is None:
            self._load()
        import torch

        log_prices = np.log(prices)
        with torch.inference_mode():
            quantiles, _ = self._pipe.predict_quantiles(
                inputs=torch.tensor(log_prices, dtype=torch.float32),
                prediction_length=horizon,
                quantile_levels=[0.1, 0.5, 0.9],
            )
        paths = quantiles.detach().cpu().numpy()
        if paths.shape != (1, horizon, 3) or not np.isfinite(paths).all():
            raise ValueError(
                f"Invalid Chronos quantile forecast with shape {paths.shape}"
            )
        return paths[0].astype(float) - log_prices[-1]

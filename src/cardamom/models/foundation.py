"""Optional pretrained Chronos-Bolt adapter."""

from __future__ import annotations

import numpy as np

from .base import Forecaster


class Chronos(Forecaster):
    """Optional: Amazon Chronos-Bolt, a pretrained open-source time-series foundation model.

    Zero-shot (no training on your data). Needs `pip install torch chronos-forecasting`
    and downloads weights from Hugging Face on first use.
    """

    name = "chronos"

    def __init__(
        self, model_id: str = "amazon/chronos-bolt-small", device: str = "cpu"
    ):
        self.model_id, self.device, self._pipe = model_id, device, None

    def _load(self):
        import torch
        from chronos import BaseChronosPipeline

        self._pipe = BaseChronosPipeline.from_pretrained(
            self.model_id, device_map=self.device, torch_dtype=torch.float32
        )

    def predict_path(self, weekly, horizon):
        import torch

        if self._pipe is None:
            self._load()
        lp = np.log(weekly["price"].to_numpy(dtype="float32"))
        quantiles, _ = self._pipe.predict_quantiles(
            context=torch.tensor(lp), prediction_length=horizon, quantile_levels=[0.5]
        )
        return quantiles[0, :, 0].numpy().astype(float) - float(lp[-1])

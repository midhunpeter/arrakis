# LightGBM walk-forward comparison

Neither LightGBM variant beat naive at any horizon in the recent three-year
window. In the longer window, `lgbm` had positive skill at weeks 5, 6 and 7.
`lgbm_quantile` had positive skill at week 7. The best improvements were
1.87% and 1.49%, respectively. Neither model passed the existing promotion
gate at any horizon.

## Configuration selection

The expanding-window search used four-week origins in 2019 and targets
strictly before 1 January 2020. This keeps both evaluation windows outside
tuning and meets the requested pre-2023 limit. The point variant minimized
mean log MAE across horizons. The quantile variant minimized mean pinball
loss across all three quantiles and horizons. Both used the original
features and a fixed random seed.

| Trees | Max leaves | Min samples per leaf | Point log MAE | Quantile mean pinball |
| ---: | ---: | ---: | ---: | ---: |
| 60 | 4 | 30 | **0.245116** | **0.081941** |
| 100 | 8 | 20 | 0.248545 | 0.087197 |

There were four LightGBM configurations across the two objectives. The
trial log contains six LightGBM rows, including the final evaluation of the
two selected configurations. Three additional rows record the corresponding
naive controls. The latest completed data week was 13 December 2026. The
evaluation windows have been inspected previously.

[Selection summary](../results/lightgbm_selection.json) ·
[Trial log](../results/trials.csv) ·
[Full evaluation metrics](../results/metrics/b286ac1eb25a45119b18188454f20b6d.csv)

## Results by horizon

Skill is the percentage reduction in log MAE versus naive. Pinball losses
are in log-change units and listed in q10 / q50 / q90 order. Coverage is
observed coverage for the nominal 80% band. The frozen residual bands use
only calibration errors whose targets precede the test window. The native
bands come from the three quantile regressions, sorted within each horizon
to handle crossings. The quantile model's point forecast is its resulting
median in both rows of the comparison.

### Point LightGBM with frozen residual bands

| Weeks | Recent skill | Recent pinball q10 / q50 / q90 | Recent coverage | Since 2020 skill | Since 2020 pinball q10 / q50 / q90 | Since 2020 coverage |
| ---: | ---: | --- | ---: | ---: | --- | ---: |
| 1 | -8.38% | 0.00611 / 0.01474 / 0.00850 | 87.18% | -6.20% | 0.00901 / 0.02013 / 0.01166 | 75.58% |
| 2 | -15.36% | 0.01015 / 0.02149 / 0.01208 | 84.62% | -4.87% | 0.01499 / 0.03301 / 0.01628 | 63.95% |
| 3 | -28.73% | 0.01097 / 0.02655 / 0.01719 | 89.74% | -2.60% | 0.01984 / 0.04434 / 0.02257 | 73.81% |
| 4 | -17.43% | 0.01437 / 0.03666 / 0.01930 | 79.49% | -2.23% | 0.01976 / 0.05140 / 0.02669 | 68.67% |
| 5 | -17.63% | 0.01862 / 0.04278 / 0.02217 | 89.47% | +0.49% | 0.02210 / 0.06757 / 0.02892 | 77.11% |
| 6 | -29.13% | 0.01888 / 0.04814 / 0.02668 | 78.95% | +1.54% | 0.02609 / 0.08913 / 0.03201 | 77.11% |
| 7 | -27.59% | 0.02111 / 0.05046 / 0.03163 | 71.05% | +1.87% | 0.03420 / 0.07402 / 0.04413 | 67.90% |
| 8 | -23.14% | 0.02500 / 0.06236 / 0.03434 | 84.21% | -2.43% | 0.02412 / 0.08166 / 0.04518 | 83.75% |
| 9 | -27.54% | 0.02794 / 0.06494 / 0.03562 | 75.68% | -6.40% | 0.02845 / 0.09855 / 0.05355 | 82.72% |
| 10 | -36.47% | 0.03079 / 0.06715 / 0.03934 | 83.78% | -9.07% | 0.03675 / 0.11238 / 0.05661 | 74.07% |
| 11 | -37.96% | 0.02884 / 0.07041 / 0.04224 | 83.78% | -7.70% | 0.03481 / 0.12136 / 0.06232 | 77.22% |
| 12 | -26.29% | 0.02990 / 0.07335 / 0.04411 | 81.08% | -9.02% | 0.05622 / 0.11756 / 0.07189 | 58.97% |

### Quantile LightGBM with frozen residual bands

| Weeks | Recent skill | Recent pinball q10 / q50 / q90 | Recent coverage | Since 2020 skill | Since 2020 pinball q10 / q50 / q90 | Since 2020 coverage |
| ---: | ---: | --- | ---: | ---: | --- | ---: |
| 1 | -9.68% | 0.00579 / 0.01544 / 0.00741 | 87.18% | -5.34% | 0.00864 / 0.01976 / 0.01050 | 74.42% |
| 2 | -6.68% | 0.00905 / 0.02055 / 0.01148 | 89.74% | -2.66% | 0.01860 / 0.03303 / 0.01569 | 51.16% |
| 3 | -17.64% | 0.01168 / 0.02456 / 0.01667 | 92.31% | -0.27% | 0.01836 / 0.04741 / 0.02072 | 76.19% |
| 4 | -14.40% | 0.01591 / 0.03977 / 0.02023 | 82.05% | -3.43% | 0.01523 / 0.05469 / 0.02467 | 81.93% |
| 5 | -8.68% | 0.01876 / 0.04239 / 0.02335 | 86.84% | -0.55% | 0.02123 / 0.06392 / 0.02842 | 83.13% |
| 6 | -21.47% | 0.01733 / 0.04876 / 0.02710 | 84.21% | -1.21% | 0.02267 / 0.07059 / 0.03059 | 80.72% |
| 7 | -19.91% | 0.01946 / 0.05247 / 0.03098 | 86.84% | +1.49% | 0.02696 / 0.06296 / 0.04097 | 80.25% |
| 8 | -16.70% | 0.02123 / 0.05962 / 0.03295 | 81.58% | -1.85% | 0.02281 / 0.07746 / 0.04447 | 91.25% |
| 9 | -17.09% | 0.02372 / 0.06241 / 0.03317 | 81.08% | -5.26% | 0.02612 / 0.09681 / 0.05094 | 83.95% |
| 10 | -16.53% | 0.02486 / 0.06165 / 0.03744 | 91.89% | -4.51% | 0.03030 / 0.10473 / 0.05000 | 81.48% |
| 11 | -18.86% | 0.02811 / 0.06279 / 0.03767 | 91.89% | -4.00% | 0.03627 / 0.11471 / 0.05647 | 69.62% |
| 12 | -14.42% | 0.02847 / 0.06994 / 0.03960 | 89.19% | -4.57% | 0.04262 / 0.10649 / 0.06222 | 66.67% |

### Quantile LightGBM with native bands

| Weeks | Recent skill | Recent pinball q10 / q50 / q90 | Recent coverage | Since 2020 skill | Since 2020 pinball q10 / q50 / q90 | Since 2020 coverage |
| ---: | ---: | --- | ---: | ---: | --- | ---: |
| 1 | -9.68% | 0.00501 / 0.01472 / 0.00702 | 87.18% | -5.34% | 0.00662 / 0.01912 / 0.01056 | 76.74% |
| 2 | -6.68% | 0.00805 / 0.02101 / 0.01077 | 84.62% | -2.66% | 0.01181 / 0.03131 / 0.01628 | 69.77% |
| 3 | -17.64% | 0.01058 / 0.02608 / 0.01505 | 87.18% | -0.27% | 0.01477 / 0.03770 / 0.02156 | 75.00% |
| 4 | -14.40% | 0.01311 / 0.03705 / 0.01885 | 84.62% | -3.43% | 0.01708 / 0.04611 / 0.02731 | 68.67% |
| 5 | -8.68% | 0.01441 / 0.03965 / 0.02120 | 89.47% | -0.55% | 0.01890 / 0.04841 / 0.02974 | 73.49% |
| 6 | -21.47% | 0.01599 / 0.04487 / 0.02585 | 84.21% | -1.21% | 0.02205 / 0.05598 / 0.03007 | 71.08% |
| 7 | -19.91% | 0.01475 / 0.05047 / 0.02850 | 86.84% | +1.49% | 0.02425 / 0.05941 / 0.03230 | 71.60% |
| 8 | -16.70% | 0.01883 / 0.05944 / 0.03135 | 89.47% | -1.85% | 0.02630 / 0.06599 / 0.03799 | 71.25% |
| 9 | -17.09% | 0.02366 / 0.06115 / 0.03769 | 81.08% | -5.26% | 0.02757 / 0.07141 / 0.04283 | 72.84% |
| 10 | -16.53% | 0.02235 / 0.06241 / 0.03911 | 78.38% | -4.51% | 0.02779 / 0.07504 / 0.04332 | 72.84% |
| 11 | -18.86% | 0.02191 / 0.06531 / 0.04039 | 81.08% | -4.00% | 0.03294 / 0.07727 / 0.04816 | 73.42% |
| 12 | -14.42% | 0.02559 / 0.07137 / 0.04547 | 81.08% | -4.57% | 0.03054 / 0.07787 / 0.04886 | 74.36% |

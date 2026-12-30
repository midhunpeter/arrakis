# E3 external-feature decision

**Deferred.** The local E2 inventory found no eligible release history. The workspace check
confirmed that `data/external/` and `src/cardamom/exog/` are absent. Zero external groups
qualified or were evaluated. A2 could not freeze an external configuration because no
source or loader was verified. The official promotion gate is unevaluated and the
ablation marks the challenger `INELIGIBLE`. The later-release mutation test requires
a verified source and a fitted model and was therefore deferred.

## Sources deferred in plan order

| Source | Missing evidence |
| --- | --- |
| Idukki/Kerala rainfall | Historical releases with station or grid, units, aggregation boundaries, publication schedule and timezone, and vintages for revisions. |
| USD/INR | Historical rate releases with quote convention, market close and timezone, holiday treatment, and first availability. |
| Festival calendar | Archived calendars with publication dates that show which festival dates were known at issuance. |
| Exports/imports | Historical monthly releases with units, publication timestamps, and revision vintages. |

Every revised series needs release-time vintages. A two-column source requires evidence
of a conservative publication lag and nonrevision. Usable external training and
calibration start dates are unknown.

## Coverage on the official grid

[Origin availability](origin_availability.csv) covers all scheduled origins, including
imputed origins and origins without eligible targets, in both tests and prior calibration
periods. It uses the original origin grid and the saved weekly snapshot through
2026-12-13. The reconstructed eligible case counts match the
[E1 scores](../../metrics/678b0aee714843e7aef62fa5c1e43dc6.csv) for naive and the original Ridge at all horizons.
Zero training weeks have a verified external feature. No external forecast was issued
on this grid, so training fit counts and fallback rates are undefined.

| Window | Phase | Scheduled origin range | Grid origins | Origins with eligible cases | Eligible origin–horizon cases | Origins with verified external feature |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| recent_3y | calibration | 2020-12-13 to 2023-11-12 | 39 | 38 | 429 | 0 |
| recent_3y | test | 2023-12-17 to 2026-11-15 | 39 | 39 | 456 | 0 |
| since_2020 | calibration | 2018-08-26 to 2019-12-15 | 18 | 18 | 198 | 0 |
| since_2020 | test | 2020-01-05 to 2026-11-29 | 91 | 86 | 985 | 0 |

## Four-week focus

| Window | Naive cases | Original Ridge cases | Paired cases | Original Ridge test cases unavailable for pairing | Prior calibration cases | Last prior calibration target | Δskill vs Ridge |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| recent_3y | 39 | 39 | 0 | 39 | 37 | 2023-12-10 | unavailable |
| since_2020 | 83 | 83 | 0 | 83 | 17 | 2019-12-29 | unavailable |

The [ablation rows](../../ablation.csv) cover both windows and all 12 horizons. The
naive and Ridge full counts are saved E1 denominators. Each denominator is excluded
from pairing because the challenger has zero forecasts. The blank fields represent
unmeasured scores and diagnostics. No E3 trial or metrics file was created.

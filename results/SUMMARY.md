# Observed experiment results

## Forecast metrics

| split | model | mae | rmse | top20_revenue_capture |
| --- | --- | --- | --- | --- |
| validation | Training mean | 669.4569 | 3111.9916 | 0.2006 |
| validation | Historical spend | 461.4354 | 2056.7018 | 0.6822 |
| validation | XGBoost | 468.0115 | 2277.0358 | 0.6848 |
| test | Training mean | 739.9128 | 3011.8968 | 0.198 |
| test | Historical spend | 543.222 | 1804.7979 | 0.6609 |
| test | XGBoost | 553.9171 | 2093.427 | 0.6675 |

## Return prediction

| split | model | auroc | average_precision | brier |
| --- | --- | --- | --- | --- |
| validation | Training prevalence | 0.5 | 0.5151 | 0.2507 |
| validation | Recency heuristic | 0.5934 | 0.59 | 0.2989 |
| validation | XGBoost | 0.701 | 0.7391 | 0.2197 |
| test | Training prevalence | 0.5 | 0.5909 | 0.2532 |
| test | Recency heuristic | 0.5572 | 0.6196 | 0.3171 |
| test | XGBoost | 0.6786 | 0.7749 | 0.2341 |

## Campaign scenario (assumptions, not measured outcomes)

| policy | contacts | spend | scenario_incremental_contribution |
| --- | --- | --- | --- |
| Predicted value | 250 | 500 | 26593.5049 |
| Historical spend | 250 | 500 | 25912.3021 |
| Return probability | 250 | 500 | 24688.6333 |
| Random (expectation) | 250 | 500 | 4921.2643 |
| No campaign | 0 | 0 | 0.0 |

## Figures

![campaign_policy](campaign_policy.png)

![campaign_sensitivity](campaign_sensitivity.png)

![explainability](explainability.png)

![forecast_error](forecast_error.png)

![retention](retention.png)

![revenue_capture](revenue_capture.png)

![segment_retention](segment_retention.png)

![segment_value](segment_value.png)

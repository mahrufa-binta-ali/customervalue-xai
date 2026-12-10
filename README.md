# CustomerValue-XAI

**Explainable 60-day customer value forecasting and marketing budget allocation**

A reproducible business analytics project connecting retail customer intelligence, predictive modelling, and decision science. It asks whether historical purchase behavior can forecast future customer value and support budget-constrained marketing decisions under explicit assumptions.

> Research portfolio experiment, not a live marketing system. No randomized campaign data are available; simulated marketing returns are not causal estimates.

## Executive findings

| KPI | Observed result |
|---|---:|
| Original invoice lines | 541,909 |
| Identifiable customer accounts retained | 4,371 |
| October test cohort | 2,151 |
| Test-period gross purchase revenue | £1,554,818.61 |
| XGBoost repeat-purchase AUROC | 0.6786 |
| Top 20% revenue capture (XGBoost) | 66.75% |

**Key takeaway:** historical spending is the stronger numerical revenue forecast in this benchmark, while XGBoost offers slightly better value ranking and materially stronger repeat-purchase discrimination than a recency heuristic. Campaign gains are hypothetical and not experimentally observed.

## Business questions

- Which existing customers are likely to purchase again within 60 days?
- Can machine learning outperform a historical-spend forecast for future purchase revenue and customer prioritization?
- How do customer segments differ in future gross and net purchase revenue?
- How do budget, assumed uplift, and contribution margin change the economic case for a campaign?

## Dataset and cleaning

[UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail), Chen (2015), DOI [10.24432/C5BW33](https://doi.org/10.24432/C5BW33), CC BY 4.0. The original dataset contains 541,909 invoice line items from a UK-based online retailer, December 2010–December 2011. It includes many wholesale customers. Exclude missing customer IDs, invalid dates/prices/quantities and missing invoice/product IDs. Treat negative quantities and cancellation-prefixed invoices as returns/reversals. Preserve duplicate rows because transaction-line identity is unavailable; their possible effect is a limitation. No raw customer data or individual identifiers are published. Positive purchase revenue excludes cancellations; net revenue subtracts recorded reversals. Neither is observed profit.

## Chronological experiment

Each prediction concerns customers with at least one positive purchase during the previous 90 days. This is an existing-customer cohort, not acquisition modelling. All features are computed strictly before the cutoff. The target is the following 60-day gross positive purchase revenue and an indicator of any positive purchase in that window. A customer may recur in multiple chronological cohorts; this evaluates forecasting future activity of existing customers, not generalization to unseen customers.

| Snapshot | Cutoff | Observation window | Outcome window (end exclusive) |
|---|---|---|---|
| Training | 2011-06-01 | Previous 90 days | June 1–July 31 (exclusive) |
| Validation | 2011-08-01 | Previous 90 days | August 1–September 30 (exclusive) |
| Test | 2011-10-01 | Previous 90 days | October 1–November 30 (exclusive) |

Outcome windows do not overlap. Model settings are fixed; validation is used only for monitoring, not hyperparameter selection. Historical observations can overlap across snapshots, as would be expected in recurring operational forecasts.

![CustomerValue-XAI chronological analytics workflow](assets/analytics-workflow.svg)

### Models and metrics

- Revenue: training-mean baseline, previous gross revenue scaled to 60 days, fixed XGBoost regression with nonnegative-clipped outputs. Evaluate MAE, RMSE, total revenue and actual gross revenue captured by the top-ranked 20%. Ties are resolved deterministically by row order.
- Repeat purchase: training prevalence, recency heuristic, XGBoost classifier. Evaluate AUROC, average precision and Brier score. The recency heuristic is a ranking score, not a calibrated probability; its Brier score is descriptive.
- Segments: four explicit rules based on training-cohort median recency, gross revenue and order frequency. Segments are interpretable business categories, not inferred causal groups. A lack of a purchase in 60 days is not permanent churn.
- Explainability: exact TreeSHAP contributions to the raw XGBoost regression forecast in GBP, before clipping. Additivity is checked. Feature contributions are not causal effects.

### Marketing decisions

Under a scenario with contribution margin m, proportional incremental gross revenue uplift u, contact cost c, and budget B, rank customers by `m × u × predicted future gross revenue − c`. Contact at most `floor(B/c)` customers, only when the predicted incremental contribution is positive. This is optimal under the simplified assumptions of equal contact costs, constant uplift and margin, and no interactions or capacity constraints beyond the budget.

For the selected customers, evaluate the hypothetical incremental contribution using held-out observed baseline gross revenue: `m × u × observed gross revenue − contact spend`. Compare historical-spend ranking, repeat-purchase probability ranking, expected random selection (same number of contacts), and no campaign. The alternative rankings use the same contact count as the value policy to isolate ranking differences; they are not independently optimized. Sweep 3 margins, 4 uplift assumptions and 3 budgets. Campaign cost is £2 per contact in this illustrative scenario. Historical gross revenue is not observed treated revenue, and true treatment uplift may vary by customer or be negative. These numbers cannot establish actual campaign ROI.

## Run locally

Python 3.10+; CPU only. Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python run.py
```

If the download fails, download and extract the workbook from the official dataset page, save it as `data/online_retail.xlsx`, then run `python run.py --data data/online_retail.xlsx`. CSV with the original column names is also accepted. Do not commit `data/`. The committed benchmark is already documented below. If you rerun the experiment, `python publish_results.py` generates a separate `results/BENCHMARK_REPORT.md` without replacing the curated README; `python render_decision_charts.py` refreshes the three supplemental decision charts. Reconcile any changed numerical findings manually before publishing.

## Results

<!-- RESULTS_START -->

### 1. Forecasting and prioritization are different objectives

| Test model | MAE (£) ↓ | RMSE (£) ↓ | Top 20% revenue capture ↑ | Total forecast (£) |
|---|---:|---:|---:|---:|
| Training mean | 739.91 | 3,011.90 | 19.80% | 990,657.64 |
| Historical spend | **543.22** | **1,804.80** | 66.09% | 1,457,389.34 |
| XGBoost | 553.92 | 2,093.43 | **66.75%** | 1,022,131.13 |

![Forecast error](results/forecast_error.png)
![Aggregate revenue forecast bias](assets/forecast-bias.png)
![Revenue capture](results/revenue_capture.png)

XGBoost underpredicts aggregate test revenue by 34.26%; the historical-spend baseline underpredicts by 6.27%. The 0.66 percentage-point ranking advantage is modest, descriptive and not established statistically. Use the historical baseline for numerical forecasting in this benchmark; investigate machine-learning ranking for prioritization. The training-mean ranking is determined by deterministic tie ordering, not meaningful customer differentiation.

### 2. Repeat-purchase prediction

| Test model | AUROC ↑ | Average precision ↑ | Brier ↓ |
|---|---:|---:|---:|
| Training prevalence | 0.5000 | 0.5909 | 0.2532 |
| Recency heuristic | 0.5572 | 0.6196 | 0.3171 |
| XGBoost | **0.6786** | **0.7749** | **0.2341** |

![Retention discrimination](results/retention.png)

XGBoost improves AUROC by 12.14 percentage points over the recency heuristic. Test repeat-purchase prevalence was 59.09%, compared with 48.39% in training. This predicts a positive purchase within 60 days, not permanent churn; calibration remains imperfect.

### 3. Customer segmentation and concentration

| Segment | Customers | 60-day repeat-purchase rate | Future gross revenue |
|---|---:|---:|---:|
| Champions | 785 | 71.59% | £1,023,723.54 |
| At-risk high value | 384 | 59.38% | £323,954.73 |
| Active / developing | 415 | 48.43% | £82,485.78 |
| Dormant / low value | 567 | 49.38% | £124,654.56 |

![Customer concentration](assets/segment-concentration.png)
![Segment value](results/segment_value.png)
![Segment retention](results/segment_retention.png)

Champions constitute 36.49% of the cohort but generate 65.84% of its future gross revenue. The at-risk high-value label reflects historical spending and recency rules, not a validated churn classification. Training thresholds: median recency 26.61 days, gross £400.30, orders 1. The frequency threshold is weak (at least one order is already required for eligibility); the champion segment is effectively a recency-spend group in this run.

### 4. Explainability

![Global TreeSHAP contributions](results/explainability.png)

Historical net purchase revenue, recent gross purchase revenue and historical gross purchase revenue have the largest mean absolute TreeSHAP contributions (£218.04, £123.44 and £66.33). Correlated features can share attribution, and these magnitudes do not establish causal marketing drivers.

### 5. Marketing resource allocation

At £500 budget, £2 per contact, 30% assumed contribution margin and 10% assumed proportional gross revenue uplift:

| Targeting policy | Contacts | Scenario incremental contribution |
|---|---:|---:|
| Predicted value | 250 | £26,593.50 |
| Historical spending | 250 | £25,912.30 |
| Repeat-purchase probability | 250 | £24,688.63 |
| Random (expected) | 250 | £4,921.26 |
| No campaign | 0 | £0.00 |

![Campaign decision](assets/campaign-decision.png)
![Original campaign policy comparison](results/campaign_policy.png)
![Sensitivity to assumed uplift](results/campaign_sensitivity.png)

Predicted-value targeting selects accounts with £903,116.83 in observed baseline gross revenue versus £880,410.07 for historical-spend targeting. Under the central scenario its incremental contribution is £681.20 higher (+2.63%). This is **not realized profit**. High assumed returns reflect the low illustrative contact cost and a concentrated high-spend cohort. At fixed selection, zero uplift would lose the £500 contact spend; break-even uplift would be about 0.185% under the assumed 30% margin. True campaign response, discounts, opt-out rates, fulfilment costs and margin variation are unobserved. The proportional uplift model favors high-baseline-revenue customers by construction.

### Reproducibility and data quality

The supplied run reports 541,909 original rows, 135,080 missing-customer rows (24.93%), 406,789 retained lines and 4,371 distinct identified accounts. The audit's `exact_duplicate_rows_retained` field counts duplicates in the raw selected columns before filtering (5,270); it should not be read as an exact post-filter count. The workbook hash is recorded in [manifest.json](results/manifest.json), but the original workbook was not independently rerun here. Four automated tests passed during local review of the starter code. All supplied aggregate files are included, and the extra three decision charts can be reproduced with `python render_decision_charts.py`.

Full evidence: [generated summary](results/SUMMARY.md) · [revenue metrics](results/value_metrics.csv) · [retention metrics](results/retention_metrics.csv) · [campaign scenarios](results/campaign_scenarios.csv) · [segments](results/segments.csv) · [data audit](results/data_audit.json).

<!-- RESULTS_END -->

## Output artifacts

`results/` contains data audit, snapshot summary, revenue and retention metrics, segment statistics, campaign scenarios, TreeSHAP aggregate contributions, reproducibility manifest, eight figures and a generated Markdown summary. Customer IDs are never exported.

## Limitations

Single historical retailer and one held-out season; no customer acquisition modelling, no observed costs or campaign treatments, no individual causal uplift, no true lifetime horizon, no independent external validation, and no uncertainty intervals or repeat-seed estimates. Wholesale customers and extreme spenders may dominate aggregate revenue metrics. The results apply only to the constructed eligible cohorts. Do not use this project to make actual marketing or credit decisions without further validation.

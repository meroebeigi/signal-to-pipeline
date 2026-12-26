# Phase 2, Step 4 — Olist merchandise-value forecasting and commercial intelligence

**Status:** Completed private noncommercial historical research. Forecasts estimate the recorded value of marketplace order items by purchase date. Operational company revenue forecasting remains dependent on authorized financial and accounting data.

## 1. Data, provenance and target

The [Phase 1 Olist audit](phase-1-olist-data-audit.md) established source provenance, file integrity, order-item grain and calendar coverage limitations. Attribution: Olist, [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0. Project transformations are independently developed. Source data and trained artifacts remain local; public release of data-bearing outputs requires separate review.

Two audited files supply this benchmark: the orders table supplies purchase date and order key, and the order-items table supplies item price, freight, seller and item position. The eligibility guard verifies both audited file fingerprints and the documented many-to-one order-item join. The dedicated derived research contract specifies the allowed features, target, time window and evaluation policy. Generic model serving and operational mode remain denied.

The prediction target is the daily sum of recorded item prices across all order statuses. Do not select orders by their later final status; doing so could introduce future information. A purchase with a recorded item contributes to merchandise value even if it was later canceled. This is a marketplace gross merchandise-value proxy in source currency units. Refunds, commissions, discounts, taxes, costs, financial recognition, payment settlement and actual profit are unavailable or outside this target. No net revenue claim is made.

## 2. Establish observable time coverage

The audit identified sparse historical boundary months. Inspect daily joined order-item coverage from February 2017 through August 2018. August 30–31 contain five order records but no item-value records; September and October are sparse. Exclude the late archive boundary and use February 1, 2017 through August 26, 2018. All 572 retained calendar days have at least one recorded order and one item; no missing dates were filled with zero. The end boundary still shows a decline during August 20–26, so report sensitivity excluding that final test week. Calendar-day coverage is observed in the release and does not prove complete marketplace event capture.

The aggregate series preserves 98,162 recorded orders, of which 97,448 have at least one recorded item. Every item is joined exactly once. Validate uniqueness of order and order-item keys, nonnegative item and freight values, complete dates, and no lost item rows in the parent join. Aggregate item price and freight independently. No payments, reviews or additional fact-table joins multiply the item grain.

## 3. Commercial intelligence features

| KPI | Calculation | Observation |
|---|---|---:|
| Recorded merchandise value | Sum of item prices | 13,410,834.05 |
| Recorded freight value | Sum of item freight | 2,226,185.50 |
| Recorded orders | Unique order keys | 98,162 |
| Orders with items | Unique orders represented in item records | 97,448 |
| Item-order coverage | Orders with items / recorded orders | 99.27% |
| Average item-order value | Merchandise value / orders with items | 137.62 |
| Active sellers | Distinct seller IDs per daily or monthly interval | Reported per period |
| Month-over-month growth | Change between adjacent full calendar months | Reported per period |

The monthly report contains 18 full calendar months and one partial August 2018 month through the 26th. Month-over-month growth is suppressed for the partial month. The commercial overview uses distinct seller counts per period, so monthly counts are recomputed from transaction facts rather than summed from daily counts. July 2018 recorded 895,507.22 in merchandise value, 6,292 orders, 6,273 orders with items and 1,261 active sellers. June-to-July merchandise value increased 3.51%.

![Daily historical trend](../analysis/results/v2/olist-forecasting/historical_trend.png)
![Monthly commercial KPIs](../analysis/results/v2/olist-forecasting/commercial_kpis.png)

## 4. Forecast designs and leakage controls

Compare a weekly seasonal naive baseline, additive damped Holt-Winters, XGBoost and PyTorch MLP on the same seven-day horizons. The first is a simple weekly repetition baseline; the statistical smoother models evolving level and trend plus weekday seasonality. Its smoothing coefficients are fitted by minimizing historical squared one-step errors with bounded optimization, with fixed trend damping 0.98. XGBoost uses 100 trees, depth 3 and learning rate 0.05. PyTorch uses 32- and 16-unit hidden layers, ReLU, Adam and mean squared error over 45 epochs, with training-only feature and target standardization.

The two machine learning models use lag 1, 7, 14 and 28 days; trailing means of the previous 7 and 28 days; sine and cosine weekday encoding; and time index. Each forecast starts from the observed history at its origin, then recursively feeds earlier predictions into later future steps. Actual merchandise from the seven-day horizon is never used as a lag during that forecast. All candidate hyperparameters are fixed in the script. Values are clipped at zero. No synthetic observations or future final order statuses enter training.

## 5. Rolling-origin evaluation and intervals

Use 24 consecutive nonoverlapping seven-day evaluation horizons. Initial origins train using only observations before that future week.

| Stage | Origins | Forecast dates | Role |
|---|---:|---|---|
| Initial history | — | Feb 1, 2017 to Mar 11, 2018 | First model fit |
| Development | 12 | Mar 12 to Jun 3, 2018 | Choose model by weekly WAPE and calibrate intervals |
| Held-out rolling test | 12 | Jun 4 to Aug 26, 2018 | Evaluate fixed candidate configurations |

Refit at each origin with all prior observed data, including earlier evaluation weeks after those observations become available. Evaluate 84 daily and 12 weekly outcomes for each phase. Report mean absolute error (MAE), root mean squared error (RMSE), weighted absolute percentage error (WAPE) and signed aggregate forecast bias. Weekly metrics compare seven-day sums, while daily metrics reveal day-to-day accuracy.

For each model, calculate an 80% nominal symmetric interval on weekly forecast totals using the finite-sample quantile of development absolute weekly residuals. With 12 development weeks the radius is the eleventh ordered residual. Freeze the radius before testing; clip lower bound to zero. Test coverage is empirical; temporal dependence, small sample size and possible incomplete capture limit the interpretation of nominal coverage.

## 6. Held-out results

| Model | Daily WAPE | Weekly WAPE | Weekly MAE | Weekly RMSE | Weekly bias | Interval coverage |
|---|---:|---:|---:|---:|---:|---:|
| Seasonal naive | 24.45% | 15.05% | 31,593.64 | 43,511.01 | +2.24% | 83.3% |
| Holt-Winters | 18.82% | 10.50% | 22,034.19 | 35,135.47 | +2.74% | 91.7% |
| XGBoost | 18.85% | 11.39% | 23,913.41 | 35,372.69 | -0.30% | 91.7% |
| PyTorch MLP | 22.97% | 16.71% | 35,074.74 | 44,745.87 | +8.82% | 91.7% |

Holt-Winters has the lowest development weekly WAPE (12.04%) and consequently is selected before the test. Its held-out weekly WAPE is 10.50%, a 30.3% relative reduction against the seasonal naive baseline. Weekly intervals cover 11 of the 12 held-out outcomes. XGBoost is close on daily WAPE and has the lowest absolute aggregate bias; the neural network is less accurate in this modest daily history.

![Held-out forecast and calibrated interval](../analysis/results/v2/olist-forecasting/weekly_forecast.png)
![Weekly forecast accuracy comparison](../analysis/results/v2/olist-forecasting/model_comparison.png)

The final week is especially uncertain: actual recorded item value falls to 126,434.29 against the selected model forecast of 232,316.04, outside its interval. The decline at the dataset boundary may reflect recording coverage or marketplace changes. The separate boundary sensitivity report excludes the final week, preserving the model selection and interval radius, and should accompany the full results. Across the remaining 11 weeks, WAPE is 10.87% for seasonal naive, 6.63% for Holt-Winters, 7.89% for XGBoost and 13.06% for PyTorch. The selected Holt-Winters interval covers all 11 weeks in this sensitivity. The full 12-week results remain the primary comparison.

## 7. Illustrative next-week forecast

Fit each candidate using the retained history up to August 26, 2018. For August 27 through September 2, the selected statistical model estimates 110,284.26 source units with a nominal interval of 62,978.69 to 157,589.84. This is an unscored historical extrapolation beyond the contract window. The underlying archive declines sharply at this boundary, so the estimate is an illustrative archive-era projection with no validated future performance or current revenue interpretation. The output preserves each candidate's daily forecasts.

## 8. Reproduction and platform integration

Run from the root with pandas, NumPy, scipy, scikit-learn, matplotlib, XGBoost, PyTorch and joblib installed.

    python analysis/v2/olist_forecasting.py

The pipeline writes aggregate [commercial reports, rolling predictions, metrics and charts](../analysis/results/v2/olist-forecasting/), plus the [summary](../analysis/results/v2/olist-forecasting/summary.json) with audited input hashes, model selection, coverage and local artifact hash. The fitted artifacts under ignored data/processed/olist-forecasting include the seasonal smoothing state, boosted regressor, preprocessing and neural weights. No raw records or model weights are committed. The source remains a research-only contract; the active model registry is unchanged until the future Model Lab review.

A future commercial intelligence workspace can expose recorded merchandise value, order volume, average item-order value, historical trend, forecast horizon, as-of date, model comparison, and uncertainty. Link this aggregate dashboard to the separately trained Olist seller segmentation through source-scoped benchmark views. Do not project seller acquisition to revenue because funnel-to-seller coverage is partial and identity attribution is unsupported. Real revenue, CAC, ROI, CLV, gross margin and campaign attribution require authorized business data with validated accounting and consent-aware source contracts.

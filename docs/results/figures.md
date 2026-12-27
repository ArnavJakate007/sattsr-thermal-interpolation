# Result figures

The [README](../../README.md) shows the mean absolute error summary and the per-seed margins. The other charts are here. The data behind them is described in [this folder's index](README.md).

## Every method and metric

![MAE, RMSE and PSNR of linear, Farneback, TV-L1 and SatTSR on the 1-minute and 10-minute mesoscale test sets, bars from zero](../assets/results/model-comparison.png)

## PSNR margin over each baseline

The faded, hatched bars are the first 10-minute test, which was **rejected**. Its larger margin over linear blending is not a better result: the rows are different test sets and cannot be compared.

![PSNR margin of SatTSR over linear blending and over Farneback for three test sets, one dot per seed](../assets/results/performance-improvement.png)

## Uncertainty

The pre-registered calibration rule was met by 2 of 3 seeds ([record](../calibration-rerun-result.md)). σ is not a bound on the error.

![Reliability diagrams for three variance-head seeds: predicted standard deviation against observed RMSE, for all pixels and for cold cloud](../assets/results/uncertainty-calibration.png)

Predicted σ beside the actual error, seed 1337, median and 90th-percentile cases:

![Observed frame, synthesis, predicted standard deviation and absolute error for two held-out cases](../assets/results/uncertainty-cases.png)

## Full reconstruction comparisons

Test triplets were ordered by SatTSR's own error, and the median and 90th-percentile cases are shown.

### 10-minute spacing (H1′ test set, seed 1337)

![Held-out GOES-19 10-minute cases: inputs, observed middle frame, three reconstructions, error maps and the error difference between Farneback and SatTSR](../assets/reconstruction-comparison.png)

### 1-minute spacing (H1-1min test set, seed 2024)

At this spacing linear blending is already good, and Farneback is the weakest of the three.

![Held-out GOES-19 1-minute cases with inputs, observed frame, three reconstructions and error maps](../assets/reconstruction-comparison-1min.png)

Provenance: [10-minute](../assets/reconstruction-comparison.json), [1-minute](../assets/reconstruction-comparison-1min.json).

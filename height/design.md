# Can a track reveal the waves underneath?

This is a pilot for the [original question](../plan.lock.json). Keep it separate from the study of the horizontal velocity records. None of those channels are features here. This design and the weights precede retrieval of any mission from 17 through 26.

## Dates and data

The date column of the [field notes](https://github.com/SASlabgroup/DUNEXMainExp/blob/7f180077f0e8818a0e9d364cae0f28034226e669/DUNEXMainExp_notes.xlsx) assigns 15 through 19 to October 8. The spreadsheet hash is `87d76f717b1002ad08cb2d2631b0e5cbc488f1cf516707d8942ee99fde262e6d`. As specified in the [allocation](../ALLOCATION.md), exclude 17–19 from the primary comparison. Report the full ten for sensitivity. Missions 20–23 occur October 10 and 24–26 on October 11. Two distinct new days give little evidence for generalization.

Take every third sample from 12 Hz to 4 Hz, starting at index zero. Use all full 96 s windows with 48 s stride on each trajectory, starting at mission time zero. Require a complete position pair inside ±10 km of the local origin. After forecasts are saved, require all height samples to be finite and inside ±10 km to reject missing markers. Score only the central 48 s. These central segments never overlap. A deployment needs one such window and nonzero reference power. The deployment is the scoring unit. Use the same rule for all methods. No tuning on evaluation labels.

## Comparisons

* Use the zero-height estimate. Use a linear progressive Airy wave traveling directly towards shore. In the 0.045–0.55 Hz band, multiply the detrended, tapered cross-shore displacement by −i tanh(kh) with gravity 9.81 m/s². Use the local depth approximation h = 0.018(x − 100), clipped to [0.6, 6] m. This illustrative slope is an assumption.
* Fit a single gain on the training set for each candidate depth model and shift. Choose the grid entry with smallest training MSE. Also fit a supervised linear complex transfer of both axes and their products with a function of mean cross-shore position. Smooth covariance over frequency and regularize to avoid unbounded gains.
* Train dilated convolutions with smoothed position differences, derivatives and a slow cross-shore feature. A pilot network reached 0.147 mean validation skill on 15–16 after 256 minibatches on earlier data. Refit on all 1,912 eligible development windows with the same number of effective passes, 363 updates of 32 windows. Average predictions of seeds 487011, 587011 and 687011. No test-time fitting or normalization by height.
* Displace each forecast circularly by 11 s. Also rotate the order of full windows by half of the set within the deployment, reverse time in the positions and reverse the estimates back, and give the model only positions smoothed with an 8 s standard deviation. These are diagnostics. Only the time displacement appears in the original decision criterion.

## Decision and replay

Compute 1 − SSE / reference energy for each mission, average with equal weights, and compare the highest mean track model against its displaced control. Require seven eligible missions, mean skill at least 0.35, positive skill in 70% of missions and at least 0.20 median advantage over displacement. Claim a learned advantage only if it also beats the highest mean conventional method by at least 0.05, with at least 70% paired wins. Apply these gates to skill rounded to six decimals. The primary evidence remains a development split. No confirmatory claim is available from it.

The recorded forecasts have both a per-file digest and an ordered digest of all receipts made before opening heights. A replay may use different floating point libraries. Verify the frozen model files and reproduce metrics with 0.00003 absolute tolerance. The pilot uses original local weights. Training requires PyTorch 2.10.0 and psutil 7.2.2 in addition to the base environment. Retrain independently into a new directory with `python -B training.py --device cuda --to refit`. GPU drivers and versions can affect training. The scoring program runs entirely on a CPU using NumPy and SciPy.

# DUNEX velocity-only audit

**The proposed conversion is strongly supported.** Across 14 missions and 142 trajectory rows, 411,947 of 415,459 nonzero intersection candidates (99.15%) matched both centi-unit grids. At 8 s, converting the recovered bearings and dividing by 3.6 cut vector RMSE against geographic increments by 58.9%. Every mission improved over both the stored and scale-only alternatives.

## Independent calculation

I knew the hypothesis and inspected mission 1 velocity geometry before fixing [the position comparison](CHECK.md). I read only the listed mission files. For complex velocity \(v=v_E+i v_N\), compute slopes from the actual timestamps. A crossing interval with neighboring slopes \(b,a\) and its own slope \(c\) has inferred fractional knot time \(q=(c-a)/(b-a)\). Require \(|b-a|>0.001\), \(|\Im q|<10^{-9}\) and \(10^{-7}<\Re q<1-10^{-7}\). Extrapolate from the left with slope \(b\). This reconstructs a vertex from four samples without position data or a fixed knot clock.

There were 1,300,598 finite sample vectors and 415,815 intersections, of which 356 had zero speed. At 415,351 nonzero intersections, exactly one numerical course in [0,360] matched \(\arg v+2\pi k\) on a 0.01 grid within \(10^{-8}\), using all wraps including roundoff around zero. None were ambiguous. The identical tolerance for speed gave 412,303 matches including zeros, versus 82,318 when multiplying magnitude by 3.6 before testing. The 411,783 accepted adjacent spacings at most 0.60 s span 103,204.59 s, a rate of 3.990 Hz. This is a mean rate. Only 204,983 gaps lie within 10 ms of 0.25 s.

## Velocity versus position

Use the recovered numerical bearing in degrees for \(v=(s/3.6)(\sin\theta+i\cos\theta)\). Integrate piecewise linearly between recovered knots, and integrate the stored series on its native sample times. Compare both window averages to longitude and latitude increments converted to east and north meters with WGS84 curvature radii at midpoint latitude, divided by elapsed time. Out of 18,082 disjoint 96-step windows, 13,429 had finite endpoints and velocities. Of those, 12,527 (93.3%) had bracketing knots and no gap above 0.60 s.

| Alternative | Vector RMSE, m/s | Median vector error, m/s |
|---|---:|---:|
| Stored | .66765 | .46785 |
| Divide stored by 3.6 | .53780 | .39604 |
| Degree conversion using mathematical angle and divide by 3.6 | .57121 | .44226 |
| Navigation bearing only | 1.02304 | .90660 |
| Zero motion | .52694 | .39339 |
| Navigation bearing and divide by 3.6 | **.27451** | **.10699** |

The conversion improved 11,843 windows against stored values and 11,987 against scale alone. Mean displacement error fell from 4.33 m to 1.28 m. A 0.32 s maximum gap retained 11,792 windows with vector RMSE about 0.274 m/s. A scalar fitted after conversion for minimum squared error would multiply by 1.132. This residual discrepancy deserves attention.

The position and velocity products can share GPS errors. This is an internal consistency test, without independent position truth or original receiver messages. It cannot establish the exact production-code mistake, validate every knot, account for missing times or certify instantaneous velocities. Windows within deployments are correlated.

Run `python -B -I check.py DATA --out summary.json` from this folder with NumPy and h5py, where DATA contains the authorized mission files. [Summary](summary.json) contains aggregate statistics only. The numerical workload took about 1.2 CPU seconds per full run.

### Audit note

A second implementation was written without seeing the first decoder, its thresholds or its results. It knew the proposed course interpretation. Following its initial report the director excluded finite NetCDF missing markers, added a test against the saved results and formatted the script. This removed 50,314 missing velocity samples from the finite count and reduced the eligible window denominator from 13,959 to 13,429. All 12,527 scored windows and the reported error metrics were unchanged. The review estimates coverage of nonoverlapping intervals with usable endpoints, while the initial pilot requires complete positions over each rolling window. These are different denominators.

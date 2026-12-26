# BuoyScope

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Live Interactive Viewer](https://img.shields.io/badge/Viewer-Live%20GitHub%20Pages-0b6623.svg)](https://toolbloxindex.github.io/BuoyScope/)
[![Research Note PDF](https://img.shields.io/badge/Research%20Note-6--page%20PDF-1f3a5f.svg)](note/BuoyScope.pdf)

Two horizontal velocity fields in the DUNEX October 2021 drifting wave-buoy archive carry a resampling signature consistent with a GPS course in degrees passed directly to sine and cosine and multiplied by speed in km/h. A locked decoder that reads only sample times and those two velocity fields recovers candidate courses and speeds, lowering eight-second displacement MSE by **82.0%** against the published values and **39.4%** against a per-mission affine calibration on 18 reserved missions across six later dates.

[**Open live interactive viewer**](https://toolbloxindex.github.io/BuoyScope/) · [Offline HTML](BuoyScope.html) · [Six-page research note (PDF)](note/BuoyScope.pdf) · [Locked protocol](vectors/design.md) · [All mission results](vectors/confirmation.json) · [Reproduction guide](REPRODUCE.md)

![Measured displacement errors by date on all 18 reserved missions](note/six-dates.svg)

## Headline confirmation results

All nine preregistered gates passed on the 18 reserved deployments (missions 28–45, spanning October 12–18, 2021). Positions were withheld until vertex estimates and connection flags were hashed.

| Fixed comparison | Eight-second MSE (m²) | Mean skill | MSE reduction | Missions improved |
| --- | ---: | ---: | ---: | ---: |
| Published values with indicated units | 40.746 | −0.970 | 82.0% | 18 of 18 |
| Divide by 3.6 alone | 24.296 | −0.077 | 69.8% | 18 of 18 |
| No displacement | 22.836 | 0.000 | 67.9% | 18 of 18 |
| Affine fit per mission, with intercept | 12.084 | 0.415 | 39.4% | 18 of 18 |
| Recovered course and speed | **7.327** | **0.680** | | |

All methods are scored on the same **16,994 of 18,327** eligible disjoint eight-second windows (**92.7%** pooled coverage), with equal weight per mission. Skill is one minus squared vector error divided by observed displacement energy; headline MSE reductions are computed from equal-weight mission MSE means and hold on every mission and all six field dates. Removing each trace's mean displacement leaves a median within-trace skill of **0.501**.

## Why reconstruction is possible (and grid controls)

In the [released processing program](https://github.com/SASlabgroup/DUNEXMainExp/blob/7f180077f0e8818a0e9d364cae0f28034226e669/tools/buildIndividualMissionNC.py#L291-L298) (and [deposited version 1.0](https://doi.org/10.5281/zenodo.10198469)), a [VTG bearing](https://www.gpsd.io/NMEA.html#_vtg_track_made_good_and_ground_speed) reported in degrees clockwise from north is passed directly to cosine and sine and multiplied by speed in km/h, while the [file writer](https://github.com/SASlabgroup/DUNEXMainExp/blob/7f180077f0e8818a0e9d364cae0f28034226e669/tools/build_final_nc.py#L375-L409) labels the east and north components in m/s. We treat this strictly as a falsifiable hypothesis about the numeric convention in this release; the exact build history of individual files is unverified.

Because 4 Hz readings are linearly resampled onto a 12 Hz grid, each hidden reading produces a change of slope whose sub-sample timing can be solved from consecutive interval slopes. Under the candidate radian convention, the 36,001 centidegree headings from 0.00 to 360.00 have a minimum circular separation of `0.000076758` rad, well above the `1e-8` rad acceptance tolerance.

| Course grid (requiring positive speed on the 0.01 grid) | Matches |
| --- | ---: |
| Numerical course in radians, `{k / 100}` | **568,367** |
| Positive control shifted by 0.01 rad | 568,366 |
| Conventional 0.01-degree grid | 34 |
| Negative control shifted by `sqrt(2) - 1` rad | 0 |

Because shifting the grid by its own spacing leaves 568,366 of 568,367 matches intact, grid matching alone cannot identify the course origin; position agreement and the published calculation are both required to interpret the coordinates. The slope-projection decoder and the original line-intersection formulation agree on all **498,526** common nonzero corners.

## Quickstart

### Inspect in the browser

1. Open the [**live interactive viewer**](https://toolbloxindex.github.io/BuoyScope/) or download [BuoyScope.html](BuoyScope.html) and open it locally (no remote scripts, fonts, or file uploads).
2. Under **How it works**, vary the course dial and sampling phase to observe how corners survive 12 Hz linear interpolation.
3. To inspect a real trace locally, download [mission 41](https://zenodo.org/records/7757991/files/mission_41.nc?download=1) (2.3 MB) from [Zenodo 7757991](https://doi.org/10.5281/zenodo.7757991), select **Inspect a file**, and compare GPS positions, published velocities, and recovered paths. Export any trajectory row as CSV (a zero in `use_to_next` marks where interpolation must stop).

The browser reader supports unmodified releases of missions 1–5, 8–16, and 28–45 and verifies the full SHA-256 digest via Web Crypto before reading any scientific array.

### Verify offline and export a companion NetCDF

From the repository root in a clean Python 3.12 virtual environment:

```sh
python -m pip install -r requirements.txt
python -B verify.py
python -B recover.py mission_41.nc
python -B recover.py mission_41.nc --out candidate_41.nc
```

- `python -B verify.py` runs completely offline without downloading data, auditing all protocol locks, forecast digests, synthetic controls, and summary identities.
- `recover.py --out` writes a separate NetCDF classic 64-bit offset companion (`east_estimate`, `north_estimate`, vertex courses/speeds, and `use_to_next` / `dense_to_next` flags), refuses to overwrite existing files, reopens and checks the output, and leaves the original archive untouched ([field definitions](REPRODUCE.md#using-the-companion)).
- To replay the full six-date confirmation from the original Zenodo archive (472,985,572 bytes), run `python -B vectors/confirm.py fetch` followed by `python -B vectors/confirm.py check`. See [REPRODUCE.md](REPRODUCE.md) for development checks, `source_audit.py`, and JavaScript tests (`node viewer/test_engine.js`).

## Scope, sensitivity, and negative results

- **Internal consistency only:** Position and velocity originate from the same GPS receiver and can share receiver errors. No raw receiver messages are available. This study establishes neither an instrument fault nor any impact on published scientific conclusions, and is **unsuitable for navigation or safety decisions**.
- **Omitted intervals and residual gain:** Weakest mission coverage was **335 of 780** eligible windows in mission 43. Assigning zero motion to every omitted interval across the full eligible set gives **9.013 m²** versus **45.485 m²** for published fields; in practice, omitted intervals are left missing. The median post hoc speed multiplier was `1.062` and fitted rotation was `−2.59°` (neither applied).
- **Sensitivity and replication:** Restricting admitted gaps to `<= 0.32 s` retained **85.7%** coverage with an **80.8%** MSE reduction versus published values; leave-one-date-out reductions ranged from **81.1% to 83.5%** ([`vectors/sensitivity.json`](vectors/sensitivity.json)). Both an [independent development implementation](vectors/review/REPORT.md) and the [browser engine](viewer/engine.js) reproduce interval counts, coverage, and MSE across the confirmation missions.
- **Weak horizontal inertial check:** Band-passed horizontal IMU acceleration (0.065–0.24 Hz on stretches `>= 24 s` over 14 development missions) gave median zero-lag agreement of **0.031** with differentiated recovered velocity, **0.035** with twice-differentiated position, and **0.029** with differentiated published velocity (versus **0.549** between the two GPS estimates). This does not provide independent physical calibration.
- **Stopped vertical wave-height ML pilot:** A separate neural model trained to predict a vertical inertial product from horizontal positions scored **0.218** versus **0.185** for a linear model on seven later missions across two dates, missing the preregistered **0.350** score and **0.050** improvement thresholds ([`height/design.md`](height/design.md), [`height/metrics.json`](height/metrics.json)). That branch was stopped; no learned model is used to decode velocities.

## Research disclosure

Prepared by Tomás Correia (Delft University of Technology, [ORCID 0009-0002-4052-0142](https://orcid.org/0009-0002-4052-0142)). AI tools assisted with code review, adversarial auditing, exposition, and verification scripting; all reported results are programmatically verified offline via `python -B verify.py`, and independent specialist peer review remains pending.

## Sources and credit

DUNEX measurements by E. J. Rainville, J. Thomson, M. Moulton, and M. Derakhti, *Earth System Science Data* **15** (2023), 5135–5151 ([`doi:10.5194/essd-15-5135-2023`](https://doi.org/10.5194/essd-15-5135-2023)), supported by the U.S. Coastal Research Program (USCRP) and the U.S. Army Engineer Research and Development Center's Field Research Facility at Duck, North Carolina. The [Zenodo 7757991](https://doi.org/10.5281/zenodo.7757991) originals match [Dryad v2](https://doi.org/10.5061/dryad.hx3ffbgk0) in filename, size, and SHA-256. Respect the [archive conditions](https://zenodo.org/records/7757991/files/README.md) for scholarly use and attribution; no original or reconstructed measurement arrays are distributed here.

## License

Original code and documentation in this repository are licensed under the [MIT License](LICENSE). Referenced DUNEX datasets and upstream code retain their original archive terms.

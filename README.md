# BuoyScope

**Recover a buoy’s course and speed from two resampled velocity components.** Open a local DUNEX file to compare the published and recovered paths against movement measured by GPS. The decoder uses only time and two velocity fields. Positions are withheld until scoring.

[**Open live interactive viewer**](https://toolbloxindex.github.io/BuoyScope/) · [Offline HTML](BuoyScope.html) · [Six-page research note](note/BuoyScope.pdf) · [Protocol](vectors/design.md) · [All mission results](vectors/confirmation.json) · [Reproduction guide](REPRODUCE.md)

> On 18 previously unused missions across six dates, decoding lowered eight-second displacement MSE by **82.0%** against the published values and **39.4%** against a separate affine correction fitted to the reference positions of each mission. Both comparisons improved on all 18 missions. Estimates covered **92.7%** of eligible intervals.

![Measured displacement errors by date on all 18 new missions](note/six-dates.svg)

## Try it locally

1. Download [BuoyScope.html](BuoyScope.html) with the GitHub download button. Open the saved file in a current desktop browser. It contains the results and a synthetic example. There are no remote scripts, fonts or file uploads.
2. Select **How it works**. Turn the course dial, then change the sampling phase to see how a corner can survive interpolation.
3. For a real trace, download [mission 41](https://zenodo.org/records/7757991/files/mission_41.nc?download=1) (2.3 MB) from the [Zenodo archive](https://doi.org/10.5281/zenodo.7757991). Select **Inspect a file**, open the original and choose a trajectory. Compare positions, the published convention and the recovered path. Try **Largest remaining error**.
4. Save the current row as a CSV or run the Python exporter for a whole file. A zero in `use_to_next` means interpolation must stop at that vertex.

The viewer recognizes unmodified releases of missions 1–5, 8–16 and 28–45. It checks the complete SHA-256 digest before reading any scientific field. The binary offsets are specific to those 32 files. A browser without local Web Crypto support cannot verify them. Use the Python reader in that case.

## Export a local estimate

With Python 3.12 in a clean virtual environment, run from the project root. Supply the original file from the data archive.

~~~sh
python -m pip install -r requirements.txt
python -B verify.py
python -B recover.py mission_41.nc
python -B recover.py mission_41.nc --out candidate_41.nc
~~~

The last command writes a **new NetCDF companion** with inferred vertices, east and north estimates and connection flags. It refuses to overwrite an existing file, reopens and checks the output, and leaves the input unchanged. The estimates are for scholarly analysis only. [Field definitions and failure modes](REPRODUCE.md#using-the-companion).

## Why a reconstruction is possible

The [released processing program](https://github.com/SASlabgroup/DUNEXMainExp/blob/7f180077f0e8818a0e9d364cae0f28034226e669/tools/buildIndividualMissionNC.py#L291-L298) uses a GPS course directly in sine and cosine and a speed reported in km/h. A [VTG course](https://www.gpsd.io/NMEA.html#_vtg_track_made_good_and_ground_speed) is a bearing in degrees clockwise from north. The [file writer](https://github.com/SASlabgroup/DUNEXMainExp/blob/7f180077f0e8818a0e9d364cae0f28034226e669/tools/build_final_nc.py#L375-L409) labels the components east and north in m/s. The same calculation appears in the [deposited version 1.0](https://doi.org/10.5281/zenodo.10198469). This motivates a hypothesis about the numeric convention. The exact build history is unverified.

When two components are linearly resampled, their values trace straight segments. A change of slope can reveal the original reading between samples. If the reported angle was used as radians, the 36,001 possible readings from 0.00 to 360.00 degrees have well-separated directions under that convention. A sufficiently precise corner can identify a candidate. Convert that course and speed, then interpolate again only where the raw samples are reproduced.

On the six later dates, **568,367** positive-speed vertices matched both grids. A conventional centidegree grid yielded 34 matches. An offset by 0.01 radians still gave 568,366 matches. This is why the grid alone cannot establish the course origin. The [methods and controls](note/BuoyScope.pdf) show the ambiguity.

## What held up

| Fixed comparison | Eight-second MSE, m² | Mean skill |
| --- | ---: | ---: |
| Published values with indicated units | 40.746 | −0.970 |
| Divide by 3.6 alone | 24.296 | −0.077 |
| No motion | 22.836 | 0.000 |
| Fitted per mission, including offset | 12.084 | 0.415 |
| Recovered course and speed | **7.327** | **0.680** |

All methods see the same 16,994 scored windows out of 18,327 eligible. Skill is one minus squared vector error divided by observed displacement energy. Each mission has equal weight regardless of length. The two reported gains are computed from the means of mission MSEs. They are distinct from the mean skills.

* Restricting supported gaps to 0.32 s retained 85.7% of eligible windows with an 80.8% reduction versus published values. Leaving out one date at a time gave 81.1–83.5% in an [additional sensitivity analysis](vectors/sensitivity.json).
* The [independent development implementation](vectors/review/REPORT.md) enumerated angle wraps. The [browser engine](viewer/engine.js) separately reproduces every confirmation mission’s interval counts and errors. The source ships [numerical tests](viewer/test_engine.js) and [interface logic tests](viewer/test_app.js). Live browser rendering has not been visually verified.
* A [separate machine learning pilot](height/design.md) using only positions to reconstruct a vertical wave product was stopped. The network beat a linear model on all seven new-date missions, but scored 0.218 versus a required 0.350. Its 0.033 advantage fell below 0.050. [Complete results](height/metrics.json).

## Limits

**Internal consistency is the result.** The position reference and estimated course can share receiver errors. The horizontal inertial channel did not provide convincing independent validation in development. There are no raw receiver logs here. This study establishes neither an instrument fault nor an effect on an existing scientific conclusion.

The weakest coverage was **335 of 780 windows** in mission 43. The median fitted speed multiplier was 1.062 and fitted rotation was −2.59°. Neither adjustment was applied. Repeated devices, one beach and six dates constrain generalization. Keep missing intervals missing. **Unsuitable for navigation or safety decisions.**

## Sources and credit

E. J. Rainville, J. Thomson, M. Moulton and M. Derakhti, [DUNEX October 2021](https://doi.org/10.5194/essd-15-5135-2023), Duck, North Carolina. The data were collected with support from the **U.S. Coastal Research Program (USCRP)** and the U.S. Army Engineer Research and Development Center’s Field Research Facility. The [Zenodo originals](https://doi.org/10.5281/zenodo.7757991) used here match [Dryad v2](https://doi.org/10.5061/dryad.hx3ffbgk0) in filename, size and SHA-256.

Respect the [archive conditions](https://zenodo.org/records/7757991/files/README.md) for scholarly use, attribution and permission before commercial use or reproduction. No original or reconstructed measurement arrays are distributed here.

## License

Original code and documentation in this repository are licensed under the [MIT License](LICENSE). Referenced DUNEX datasets retain their original archive terms (see Sources and credit above).

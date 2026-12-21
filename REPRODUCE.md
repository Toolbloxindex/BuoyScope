# Reproducing BuoyScope

Use a clean Python 3.12 environment. The reference run used Python 3.12.14, one thread for BLAS and OpenMP, and the versions in [requirements.txt](requirements.txt). For a clean virtual environment, create one with `python -m venv .venv` and activate it first. All commands below run from the project root. Keep Python assertions enabled. Use [the scholarly archive terms and acknowledgement](README.md#sources-and-credit).

## Quick checks

~~~sh
python -m pip install -r requirements.txt
python -B verify.py
python -B vectors/synthetic.py
python -B vectors/test_clocked.py
python -B viewer/build.py --check
node viewer/test_engine.js
node viewer/test_app.js
~~~

Node 22.17.1 was used for the last two commands. No package installation is required for JavaScript. These checks cover saved protocol hashes, results, all 36,001 headings, negative controls and interface logic. They do not download data or test a browser renderer.

## Confirm the main result

~~~sh
python -B vectors/confirm.py fetch
python -B vectors/confirm.py check
~~~

The fetch step requests 472,985,572 bytes from the [Zenodo data record](https://doi.org/10.5281/zenodo.7757991). It writes only to `cache/` and verifies file sizes and MD5s. It checks for at least 5.8 GB of available disk space to preserve working space. The acquisition accounting conservatively charges the full file size before each new attempt up to 800 MB total in this study. A repeat fetch reuses complete verified files. A clean research replay can also place manually downloaded originals into that directory. The check is offline. It recomputes all predictions, verifies their identities and then compares against positions.

The [prospective study](vectors/bearing.lock.json), [design](vectors/design.md) and [implementation lock](vectors/confirmation.lock.json) precede the [forecasts](vectors/forecasts.json) and [outcomes](vectors/confirmation.json). A forecast hash combines each row’s vertex count, rounded microseconds, integer courses, integer speeds and admitted connections in a fixed order. GPS position is read only after the estimate hash matches. The [allocation](ALLOCATION.md) and field dates were fixed before testing. The 25 archive files beyond mission 45 remain unused. Local records and Git history document the order. The protocol is a local study registration with no claim of external timestamp certification.

## Development and independent replication

~~~sh
python -B data.py train
python -B vectors/pilot.py --check
python -B -I vectors/review/check.py cache --out vectors/review/summary.json
python -B vectors/sensitivity.py
python -B test_recover.py
python -B viewer/index_files.py
node viewer/test_engine.js cache
node viewer/test_app.js cache
~~~

The first step adds 280,425,649 bytes. Run the confirmation fetch above as well for the final three checks. `viewer/index_files.py` verifies every read offset against h5py. The standalone reader uses offsets only after verifying the whole file by SHA-256. The JavaScript tests compare all 18 confirmation missions, including eligible and scored intervals, course and edge counts and squared errors. The last test uses Node with simulated controls against the embedded HTML. It opens no real browser.

The [initial pilot](vectors/plan.lock.json) used geometric line intersections, 1 s start spacing and complete 12 Hz coverage of each window. [The independent run](vectors/review/REPORT.md) exploited exact time steps, accepted collinear changes, used WGS84 geometry and required valid position endpoints at disjoint intervals. The confirmation adds a forward check on all intermediate samples and requires valid positions throughout. Each study has its own denominator.

The [post hoc sensitivity script](vectors/sensitivity.py) reports date deletion and alternative weighting. It also reproduces a weak check with a separate physical channel on the 14 development missions. Filter horizontal acceleration and differenced motion to 0.065–0.24 Hz on stretches at least 24 seconds long. Take the magnitude of the normalized, complex inner product at zero lag. Median agreement was 0.031 for inertial acceleration versus differentiated recovered velocity, 0.035 versus twice-differentiated position and 0.029 versus differentiated published velocity. The two GPS estimates agreed at 0.549. This comparison does not establish a physical calibration. Filtering, rotation and timing are possible confounders. The exploratory design and the sample masks differ from the main comparison.

Optionally run `python -B source_audit.py --online` to check two Python files in the original [software ZIP](https://doi.org/10.5281/zenodo.10198469) and the [Dryad v2 record](https://doi.org/10.5061/dryad.hx3ffbgk0). This retrieves about 31.6 MB, reads the source as bytes and never runs upstream code. A local ZIP and JSON listing can be supplied with `--software` and `--listing`.

## Using the companion

Give `recover.py` a supported original. Without `--out` it prints a summary. With `--out new.nc` it creates a separate NetCDF classic 64-bit offset file. Both the source and output are checked. The file is a candidate estimate for local research. The original source clock and zero-based trajectory row identify observations.

| Field | Meaning |
| --- | --- |
| `time`, `east_estimate`, `north_estimate` | Original seconds since the Unix epoch and inferred m/s at those times, with NaN outside accepted intervals |
| `trace_index`, `seconds` | Row and fractional seconds from the first source time, one per vertex |
| `course`, `speed_kmh` | Candidate degrees clockwise from north and km/h, with a missing course at zero speed |
| `east`, `north` | Velocity in m/s at the reconstructed vertex |
| `use_to_next` | 1 only when the connection to the next vertex passes the 0.60 s and forward checks |
| `dense_to_next` | A stricter accepted connection with a maximum gap of 0.32 s |
| `max_error`, `vertex_error` | Re-encoding residual over intervening grid samples and at the vertex, in published numeric units |

Use only the admitted connections. Never join separate trajectory rows. The primary metric integrates exactly between vertices. A trapezoid rule over the sampled estimates is a different calculation. The viewer’s CSV exports one row’s vertices and the primary connection flag. No original trajectory or estimated series is committed.

## Reproduce the separate wave-height no-go

~~~sh
python -B data.py all
python -B evaluate.py check
~~~

This adds 584,945,872 bytes beyond the 14 training missions. Under the [original question](plan.lock.json) all 24 are development material for a separate, offline prediction task. [Fixed design](height/design.md) · [Forecast receipt](height/receipt.json) · [Outcomes](height/metrics.json). The original GPU fit took 26.61 seconds on a local RTX 3070. NumPy inference differed from the PyTorch path by at most 0.00000012 m on the fit checks. The trained parameters and comparison filters are in [models.npz](height/models.npz). No cloud runtime is needed to reproduce the scores.

## Auditing the publication

The main viewer is rebuilt from the brief tables and local source with `python -B viewer/build.py`. See [the note build instructions](note/README.md) for the figures and PDF. Never include a local cache, companion or CSV export in a published copy.

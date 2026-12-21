# BuoyScope

Can two velocity components preserve a GPS course even if the course convention was misread before interpolation?

**Development study.** Across 14 coastal deployments, a decoder using only two published velocity fields reduced mean squared error in eight-second displacement by **79.3%**. The comparison covers **64.5%** of eligible intervals. The reference is position from the same GPS. The result is a consistency check on one archive. A new deployment study is pending.

| Estimate | Mean squared error at 2 s (m²) | At 8 s (m²) |
| --- | ---: | ---: |
| Published vectors, using indicated units | 5.081 | 34.860 |
| Convert km/h to m/s | 2.539 | 24.516 |
| Affine transformation fitted to all displacements | 1.994 | 18.667 |
| Separate affine transformation fitted per mission | 1.559 | 11.525 |
| Decode each recoverable course before interpolation | **0.898** | **7.229** |

Each row uses the same intervals with the same position endpoints. Average over windows within mission, then give missions equal weight. The fitted comparisons deliberately see the evaluation positions. See [measurements](vectors/development.json), [locked question](vectors/plan.lock.json) and [sampling plan](ALLOCATION.md).

## Reproduce

Use Python 3.12 in a clean virtual environment.

```sh
python -m pip install -r requirements.txt
python -B vectors/synthetic.py
python -B data.py train
python -B vectors/pilot.py --check
```

The first data command downloads 280,425,649 bytes into a local cache and verifies the archive checksums. The last line recomputes the numbers for all 14 development missions. The synthetic test works offline. The project keeps the source records unchanged.

## Why this might be possible

The [DUNEX data paper](https://doi.org/10.5194/essd-15-5135-2023) describes the deployment and processing. The [VTG fields](https://www.gpsd.io/NMEA.html#_vtg_track_made_good_and_ground_speed) include a true course in degrees and speed in km/h. The [parser](https://github.com/Knio/pynmea2/blob/1.18.0/pynmea2/types/talker.py) reads both as floats. A [public processing routine](https://github.com/SASlabgroup/DUNEXMainExp/blob/7f180077f0e8818a0e9d364cae0f28034226e669/tools/buildIndividualMissionNC.py#L291-L298) uses that course directly in cosine and sine, and multiplies by the speed in km/h. The [export routine](https://github.com/SASlabgroup/DUNEXMainExp/blob/7f180077f0e8818a0e9d364cae0f28034226e669/tools/build_final_nc.py#L375-L409) labels east and north velocities in m/s. The lineage of the exact archived bytes is unverified. These sources motivate a testable hypothesis.

In a plot of one velocity component against the other, interpolation draws straight lines. Extend the lines on both sides of a turn until they meet. Even when the 12 Hz grid misses a corner, the intersection can expose the two original numbers. Check whether their magnitude is within 10⁻⁸ of a centesimal speed and their angle within 5 × 10⁻⁸ radians of a course on the unusual numerical grid.

The 36,000 possible hundredths of a degree from 0 to 359.99 produce distinct angles under this convention. The closest two are about 7.676 × 10⁻⁵ radians apart. A hit therefore picks at most one course. Interpret that value in degrees clockwise from north, convert the speed, and interpolate again. No positions or other sensors enter the decoder. [Details in code](vectors/decode.py).

## Boundaries

* There are 378,774 accepted vertices, 228 matches under a conventional heading grid and zero under a rotated control. No raw receiver log is available here to establish exact recovery of each reading.
* Slow or constant motion, parallel segments, missing samples, rounding, prior filtering and timing irregularities can defeat recovery. The pilot loses 35.5% of otherwise testable eight-second windows. Time offsets were never fitted against the displacement reference.
* These 14 deployments span four dates with repeated instruments. The overlapping windows are dependent. Effects on any published scientific conclusion have not been established.
* No navigation, warning or operational use. Use for scholarly analysis only. Review the [original conditions and credits](ALLOCATION.md#source-and-acknowledgement).

Data credit to E. J. Rainville, J. Thomson, M. Moulton and M. Derakhti, [DUNEX October 2021](https://doi.org/10.5281/zenodo.7757991), with support from the **U.S. Coastal Research Program (USCRP)** and the Field Research Facility at Duck, NC. This repository distributes original analysis code and summary statistics. It contains no measured or recovered trajectories.

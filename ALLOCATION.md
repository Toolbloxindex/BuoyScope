# Which wave did a different sensor see?

The [DUNEX measurements](https://doi.org/10.5281/zenodo.7757991) comprise 67 missions in one campaign. The public file list and paper describe the experiments. Before decoding anything, assign the missions by their recorded numbers.

* **Development.** The 24 available numbers through 26. Start with descriptive checks on the first few. Learn the first numerical models on missions through 16 and test on missions 17 through 26. This is a pilot with possible adaptation on previously viewed development results.
* **Challenge.** All available missions 28 through 45 are reserved for a new locked experiment if the pilot merits it.
* **Further reserve.** All missions with numbers above 45 stay unused until an independent protocol is fixed. Count independent testing units conservatively by mission and by acquisition date. Account for repeated hardware and temporal overlap. Drop or regroup a date split across development and evaluation before outcome analysis. The same beach, instrument design and processing constrain generalization.

No outcome from either reserve informs design. Require a study-specific data and code manifest before retrieving new outcomes. Never substitute missions on the basis of performance.

## Claims

1. Can horizontal positions reconstruct a **different sensor channel on the same float**? Only the location in the cross-shore and along-shore axes, sample times and positional validity may be supplied. The target is a preprocessed, filtered estimate of surface elevation from the motion unit. GPS velocities in the file are expressly excluded, since velocity provenance and available instruments may differ. Never use height statistics to normalize or position a prediction.
2. Can an array of other moving instruments recover the wave passing a **missing buoy**? Exclude that float's entire trajectory, except one slowly varying position estimate per query block. Provide a control with precise target positions allowed, and a control using the coarse position only. Mark any possible residual leakage. There is no legitimate new-sensor claim if the model just reads high-rate motion from a coordinate.
3. No real-time forecast is implied. Filtering, interpolation across gaps and centered analysis windows can use both future and past. This is an observational reconstruction study. No navigational, safety or storm-warning use.

The [data paper](https://doi.org/10.5194/essd-15-5135-2023) describes the processing in Section 3. Understand prior work in horizontal wave spectra and phase reconstruction from arrays including [GPS wave buoys](https://doi.org/10.1175/JTECH-D-11-00128.1) and [drifting buoys](https://doi.org/10.1016/j.oceaneng.2021.108871). Do not assume that a learned reconstruction is necessary.

## Source and acknowledgement

E. J. Rainville, J. Thomson, M. Moulton and M. Derakhti. During Nearshore Event Experiment (DUNEX), October 2021, Duck, North Carolina. The data were collected with support from the **U.S. Coastal Research Program (USCRP)** and the U.S. Army Engineer Research and Development Center's Field Research Facility. The original [data README](https://zenodo.org/records/7757991/files/README.md) asks for scholarly use, USCRP acknowledgement and prior written permission for commercial use or reproduction. Use for noncommercial research only. Keep the original measured arrays local. Any public package should contain new code and derived performance summaries with the above credit.

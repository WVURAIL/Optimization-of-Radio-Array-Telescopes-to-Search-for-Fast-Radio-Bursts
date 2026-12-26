# Optimization of Radio Array Telescopes to Search for Fast Radio Bursts

Calculations and a draft for the paper by Jeffrey B. Peterson, Kevin Bandura and Pranav Sanghavi ([arXiv:2001.06526](https://arxiv.org/abs/2001.06526)). They compare arrays of dishes and of aperture tiles that cost the same, and ask which one finds the most fast radio bursts.

| File | What it is |
| --- | --- |
| [code/cost_scaling.ipynb](code/cost_scaling.ipynb) | Detection rate against the size of one dish or tile, array comparisons and observing-run estimates |
| [code/survey_rates.ipynb](code/survey_rates.ipynb) | Rates that earlier surveys measured (formerly `scaley_kmb_mod.ipynb`) |
| [code/rate_over_cost.xltx](code/rate_over_cost.xltx) | The spreadsheet of 2019 that the arXiv version mentions. It is not corrected |
| [paper](paper/frbarray.pdf) | The authors' later draft of May 2020, never published, with the corrections |
| [comparison](comparison/results-comparison.pdf) | Results before and after the corrections |

The notebooks run with Python 3.12 and the packages in `requirements.txt`.

## Corrections, December 2026

The original notebook of May 2020 (tag `original`) gave detection rates that were too low. For the same telescope the corrected rates are about 171 times higher for α = -1, 117 times for α = -1.5 and 80 times for α = -2. Three errors are behind this. The first two made the rates too low, and the third made them too high:

- A rate per day was used as a rate per year. This made the rates about 365 times too low.
- The Boltzmann constant was 1830.64 instead of 1380.649 Jy m² K⁻¹. This made them 1.3 to 1.8 times too low.
- Equation 3 counted the collecting area twice because both polarizations are used, and it left out the noise of the second polarization. This made the limiting fluence 2√2 times too low, and the rates 2.8 to 8 times too high.

The cost of aperture tiles was also calculated with the formula for dishes, which changed the number of tiles. The conclusions stay the same: low frequencies are better, and dishes beat aperture tiles for α = -1.5 and -2. The [comparison](comparison/results-comparison.pdf) lists every change.

From September to December 2026 this page had a version without the correction of Equation 3. If you used its rates, divide them by 2.83 (α = -1), 4.76 (α = -1.5) or 8 (α = -2).

The arXiv version also used a simpler processing cost. Its rates differ from both, and so do its best element sizes for α = -1.5 and -2.

## Single-dish field of view

The [cost notebook](code/cost_scaling.ipynb) estimates the beam solid angle of one dish in square degrees. The example uses a 6 m diameter, 50% aperture efficiency and frequencies of 400 and 800 MHz. The detection rate already includes the sky fraction.

## Compare two arrays for an observing run

Run the [cost notebook](code/cost_scaling.ipynb) in order. The earlier plot cells write the three paper figures. To leave those files untouched, skip the three cells that end in `savefig`. The final examples only display results. For optional sliders, install `ipywidgets` in the notebook environment with `python -m pip install "ipywidgets>=8,<9"`, then restart the kernel and reload the JupyterLab page. You can also run this example in a new cell.

```python
compare_arrays(frequency=400, fraction=0.66, slope=-1.5, diameter=6., side=10, days=14)
```

This compares 6 m dishes with square tiles of 10 × 10 dipoles at 400 MHz, for α = -1.5 (`slope`). Both arrays have the same budget. A fractional bandwidth of 0.66 gives 264 MHz, used for both processing cost and sensitivity. The output gives the affordable number of dishes or tiles, expected detections in 14 observing days and a 95% Poisson prediction interval for that count.

For a completed survey, `rate_interval(events=3, days=2)` gives a 95% confidence interval of 0.31 to 4.38 detections **per observing day**. Both examples assume independent events at a constant rate. The intervals describe counting uncertainty only.

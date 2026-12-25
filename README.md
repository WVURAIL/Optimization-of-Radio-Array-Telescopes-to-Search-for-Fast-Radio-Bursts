# Optimization of Radio Array Telescopes to Search for Fast Radio Bursts

Calculations and a draft for the paper by Jeffrey B. Peterson, Kevin Bandura and Pranav Sanghavi ([arXiv:2001.06526](https://arxiv.org/abs/2001.06526)). They compare arrays of dishes and of aperture tiles that cost the same, and ask which one finds the most fast radio bursts.

| File | What it is |
| --- | --- |
| [code/cost_scaling.ipynb](code/cost_scaling.ipynb) | Detection rate against the size of one dish or tile |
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

The last section of the [cost notebook](code/cost_scaling.ipynb) estimates the beam solid angle of one dish in square degrees. The example uses a 6 m diameter, 50% aperture efficiency and frequencies of 400 and 800 MHz. The detection rate already includes the sky fraction.

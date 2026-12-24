# Optimization-of-Radio-Array-Telescopes-to-Search-for-Fast-RadioBursts

Optimization of Radio Array Telescopes to Search for Fast RadioBursts

## Correction, December 2026

Equation 3 counted the collecting area twice because both polarizations are used, and it left out the noise of the second polarization. This made the limiting fluence 2√2 times too low. It is now corrected in the [draft of the paper](paper/frbarray.pdf), the [notebook](code/cost_scaling.ipynb) and the [comparison with the original version](comparison/results-comparison.pdf).

In the corrected version of September 2026, the detection rates were too high: 2.83 times for α = -1, 4.76 times for α = -1.5 and 8 times for α = -2. If you used them, divide them by these numbers. The best element sizes and the comparisons between designs are the same as in that version.

These numbers apply only to that version. The original notebook of May 2020 differs in other ways too, which the comparison explains. The arXiv version also used a simpler processing cost. Its rates differ from both, and so do its best element sizes for α = -1.5 and -2.

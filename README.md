# Optimization-of-Radio-Array-Telescopes-to-Search-for-Fast-RadioBursts

Optimization of Radio Array Telescopes to Search for Fast RadioBursts

## Known error: the detection rates in the corrected draft are too high

*Added December 2026*

Equation 3 in the [corrected draft of the paper](paper/frbarray.pdf) doubles the collecting area because both polarizations are used. A burst's fluence already includes both polarizations, so the area counts only once, and the noise of the two adds up to √2 times the noise of one. The limiting fluence should be

```math
F_\mathrm{min} = \frac{\sqrt{2}\ \mathrm{SNR}_\mathrm{min}\ k\ T_\mathrm{sys}\ \tau_\mathrm{b}}{n A_\mathrm{el} \sqrt{\Delta\nu\ \tau_\mathrm{b}}}
```

This is 2√2 times higher than equation 3 gives. It is the standard radiometer equation, for example equation 3 in [Keane et al. (2018)](https://arxiv.org/abs/1706.04459) with G = nA<sub>el</sub>/2k, n<sub>p</sub> = 2 and β = 1. Equation 4 in the draft has the same error.

These numbers are too high:

- in the draft, Figure 1 and the peak rates in Section 5 (they should be about 150 to 220,000 per year)
- in the [comparison](comparison/results-comparison.pdf), the combined factors on page 1, the "New /yr" rates on page 2, the corrected Figure 1 on page 4, and the same values in its data files
- all detection rates from the [notebook](code/cost_scaling.ipynb)

To correct them, divide by (2√2)<sup>-α</sup>. That is 2.83 for α = -1, 4.76 for α = -1.5 and 8 for α = -2.

For a given α, the factor is the same for every design and frequency, so the best element sizes and the comparisons between designs don't change.

Use these factors only for the numbers listed here. The original notebook and the arXiv version differ in other ways too, which the comparison explains.

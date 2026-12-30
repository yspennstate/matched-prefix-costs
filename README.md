# When does a resource advantage persist on a chain of tasks?

Yitzchak Shmalo · 29 December 2026

[Paper](matched-prefix-costs.pdf) · [Source](matched-prefix-costs.tex) · [Results](results/)

The [underlying benchmark](https://doi.org/10.5281/zenodo.25422735) already compares the same 333 successful tasks at the endpoint. This paper asks when a resource advantage first holds for every subsequent prefix of the observed match.

One solo run was 4.316 seconds behind its helper-enabled counterpart at task 29. It was 12.684 seconds ahead by task 30. At every prefix from 30 through 333 it had lower elapsed time, uncached input, cached input and output than both helper-enabled runs. At a relative tolerance of one percent for elapsed time and total tokens, the earliest guaranteed prefix becomes 35. Weighting output differently can change the solo comparison. These are descriptive findings about four observed runs. They do not give a causal effect or a general model ranking.

## Reproduce

The input tables are copied from the [pinned public release](https://github.com/yspennstate/hunt-model-comparison/tree/0680c6b86f0078b4830cb0849cb0473ee6a83df9/analysis/owner-stop/result). The source manifest records Git object IDs. The replay requires Python 3.10 or later with SQLite window functions. No cloud account or internet connection is needed.

```
python -I -B replay.py
python -I -B validate.py
python -I -B resource_checks.py
python -I -B recheck.py
python -I -B figure.py
```

Run in a separate working copy. The programs regenerate the tables in results and the plotted coordinates in prefix-figure.tex. The supplied checksums cover the original preserved bytes. On Windows, compare text after normalizing line endings when comparing local output with a checkout. To build the PDF, run the following command twice with a current TeX installation. Pagination may vary with the TeX version.

```
pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error matched-prefix-costs.tex
```

For a quick check, compare the four rows for prefix 333 in [components.csv](results/components.csv) with Table 1. Subtract A from B and D at each of the 304 suffix lengths and take the eight column minima. The common minimum location is step 30. Then use each row of [weight_thresholds.csv](results/weight_thresholds.csv) to check both endpoint cache weights and the binding witness when the floor is positive.

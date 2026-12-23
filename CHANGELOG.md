# Changelog

## 0.2.0

- Rounding now uses the largest remainder method. Version 0.1.0 rounded every month and put the whole difference on the largest month. On very small lines, where every month rounded to zero, that put the amount in month 1 even when month 1 had zero weight, and a small positive line could get a negative month. Found by spreading 200,000 random lines: 199 had money in a zero-weight month and 2 had a negative month on a positive line. Totals were exact in every case, before and after.
- No month is now more than one cent from its exact share. Before, one month could be up to three cents out.
- Two new tests.

## 0.1.0

- First version.

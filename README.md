# budget-spreader

Spreads annual budget lines to 12 months using an even split, last year's monthly pattern, or a named profile. Each line is rounded to 2 decimals and still adds up exactly to its annual amount.

It does not connect to any system. It reads CSV files you prepare, for example for a load into a planning system, and writes CSV files.

## What it computes

- `even`: the annual amount divided by 12
- `seasonal`: weights from the line's prior-year monthly actuals
- `profile`: weights from a named profile, for example a bonus paid in March
- Weights do not need to add up to 1. Each month gets annual times its weight divided by the total weight.
- Each month is rounded down to 2 decimals. The cents left over, always fewer than 12, go one each to the months that lost the largest fraction, earliest month first on a tie (the largest remainder method). Each line adds up exactly, no month is more than one cent from its exact share, and a month with zero weight never receives anything. The annual amount is first rounded to 2 decimals (halves away from zero).
- A seasonal line falls back to even when it has no prior-year actuals or the prior-year total is zero or negative. A profile line falls back to even when the profile is missing or its weights total zero or less. Each fallback is reported with the reason.

## Install

```
pip install -e .
```

## Use

```
bspread spread examples/budget.csv --actuals examples/prior_actuals.csv --profiles examples/profiles.csv --out out
```

Writes `out/monthly_budget.csv` (line, method used, m01 to m12, total) and `out/fallbacks.csv`, and prints each fallback. An unknown method, a bad number or a month outside 1 to 12 stops the run with exit code 1.

## Input files

Budget CSV columns: `line, annual_amount, method, profile`. `method` is `even`, `seasonal` or `profile`. `profile` is needed only for the profile method.

Prior-year actuals CSV columns: `line, month, amount`. Month is 1 to 12. Missing months count as zero. Repeated rows for the same line and month are added together.

Profiles CSV columns: `profile, month, weight`. Missing months have weight zero.

The files in `examples/` are invented sample data.

## Tests

```
pip install pytest
pytest -q
```

## Limits

- A seasonal line copies last year's pattern. One-off events in last year's actuals carry into the new spread.
- If last year's total is positive but some months are negative, those months are negative in the spread too.
- Lines are matched to actuals by exact line name.
- There is no currency handling and no fiscal year offset. Month 1 is the first month of the plan year.

## License

Copyright (c) 2026 krishnafitech. All rights reserved.

You may read this code and run it for your own learning and evaluation. You may not redistribute it, sell it or reuse it in other software without written permission. See [LICENSE](LICENSE).

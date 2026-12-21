"""Spread an annual budget CSV to 12 months."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from .spread import read_budget, read_monthly, spread_line


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bspread", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("spread", help="spread each budget line to months")
    s.add_argument("budget", help="CSV with line,annual_amount,method,profile")
    s.add_argument("--actuals", help="prior-year CSV with line,month,amount (for seasonal)")
    s.add_argument("--profiles", help="CSV with profile,month,weight (for profile)")
    s.add_argument("--out", default="out")
    a = p.parse_args(argv)

    try:
        budget = read_budget(a.budget)
        actuals = read_monthly(a.actuals, "line", "amount")
        profiles = read_monthly(a.profiles, "profile", "weight")
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    results = [spread_line(b, actuals, profiles) for b in budget]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "monthly_budget.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["line", "method_used"] + [f"m{i:02d}" for i in range(1, 13)] + ["total"])
        for r in results:
            w.writerow([r.line, r.used] + [str(m) for m in r.months] + [str(sum(r.months))])
    fallbacks = [r for r in results if r.fell_back]
    with open(out / "fallbacks.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["line", "requested_method", "used_method", "reason"])
        w.writerows([r.line, r.requested, r.used, r.reason] for r in fallbacks)
    for r in fallbacks:
        print(f"fallback: {r.line} {r.requested} -> {r.used} ({r.reason})")
    print(f"{len(results)} lines spread, {len(fallbacks)} fell back to even -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

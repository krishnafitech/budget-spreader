"""Spread annual amounts to months with exact two-decimal totals."""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

CENT = Decimal("0.01")
METHODS = ("even", "seasonal", "profile")


@dataclass
class BudgetLine:
    line: str
    annual: Decimal
    method: str
    profile: str = ""


@dataclass
class Result:
    line: str
    requested: str
    used: str
    months: list[Decimal]
    reason: str = ""

    @property
    def fell_back(self) -> bool:
        return bool(self.reason)


def to_decimal(text: str, what: str) -> Decimal:
    try:
        return Decimal(text.replace(",", "").strip())
    except InvalidOperation:
        raise ValueError(f"{what}: '{text}' is not a number") from None


def read_csv(path: str | Path, need: list[str]) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in need if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(missing)}")
        return [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]


def read_budget(path: str | Path) -> list[BudgetLine]:
    out = []
    for n, r in enumerate(read_csv(path, ["line", "annual_amount", "method"]), start=2):
        method = r["method"].lower()
        if method not in METHODS:
            raise ValueError(f"row {n}: method '{r['method']}' must be one of {', '.join(METHODS)}")
        out.append(BudgetLine(r["line"], to_decimal(r["annual_amount"], f"row {n}"), method, r.get("profile", "")))
    return out


def read_monthly(path: str | Path | None, key: str, value: str) -> dict[str, list[Decimal]]:
    """Read rows of (key, month 1-12, value) into 12-item lists. Missing months are zero."""
    data: dict[str, list[Decimal]] = defaultdict(lambda: [Decimal(0)] * 12)
    if not path:
        return {}
    for n, r in enumerate(read_csv(path, [key, "month", value]), start=2):
        try:
            m = int(r["month"])
        except ValueError:
            raise ValueError(f"{path} row {n}: month '{r['month']}' is not a whole number") from None
        if not 1 <= m <= 12:
            raise ValueError(f"{path} row {n}: month {m} must be 1 to 12")
        data[r[key]][m - 1] += to_decimal(r[value], f"{path} row {n}")
    return dict(data)


def spread_by_weights(annual: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """Split annual by weights to whole cents that add up exactly (largest remainder method).

    Each month is first rounded down to a cent. The cents left over, always fewer
    than 12, go one each to the months that lost the largest fraction, earliest
    month first on a tie. So no month is more than one cent from its exact share,
    and a month with zero weight never receives anything.
    """
    annual = annual.quantize(CENT, ROUND_HALF_UP)
    total = sum(weights)
    exact = [annual * w / total for w in weights]
    months = [x.quantize(CENT, ROUND_FLOOR) for x in exact]
    left = int((annual - sum(months)) / CENT)
    order = sorted(range(len(weights)), key=lambda i: (-(exact[i] - months[i]), i))
    for i in order[:left]:
        months[i] += CENT
    return months


def spread_line(b: BudgetLine, actuals: dict[str, list[Decimal]],
                profiles: dict[str, list[Decimal]]) -> Result:
    even = [Decimal(1)] * 12
    if b.method == "even":
        return Result(b.line, "even", "even", spread_by_weights(b.annual, even))
    if b.method == "seasonal":
        prior = actuals.get(b.line)
        if prior is None:
            reason = "no prior-year actuals"
        elif sum(prior) <= 0:
            reason = f"prior-year total is {sum(prior)}"
        else:
            return Result(b.line, "seasonal", "seasonal", spread_by_weights(b.annual, prior))
        return Result(b.line, "seasonal", "even", spread_by_weights(b.annual, even), reason)
    weights = profiles.get(b.profile)
    if not b.profile:
        reason = "no profile name given"
    elif weights is None:
        reason = f"profile '{b.profile}' not found"
    elif sum(weights) <= 0:
        reason = f"profile '{b.profile}' weights total {sum(weights)}"
    else:
        return Result(b.line, "profile", f"profile:{b.profile}", spread_by_weights(b.annual, weights))
    return Result(b.line, "profile", "even", spread_by_weights(b.annual, even), reason)

import csv
from decimal import Decimal as D
from pathlib import Path

import pytest

from bspread.cli import main
from bspread.spread import BudgetLine, read_budget, spread_by_weights, spread_line

EX = Path(__file__).resolve().parents[1] / "examples"


def test_even_spread_gives_leftover_cents_to_the_first_months():
    months = spread_by_weights(D("100"), [D(1)] * 12)
    assert sum(months) == D("100.00")
    assert months[:4] == [D("8.34")] * 4 and months[4:] == [D("8.33")] * 8


def test_seasonal_weights_sum_exactly():
    prior = [D(x) for x in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)]
    months = spread_by_weights(D("1000"), prior)
    assert sum(months) == D("1000.00")
    assert months[11] == max(months)
    assert all(m == m.quantize(D("0.01")) for m in months)


def test_negative_annual_amount_sums_exactly():
    months = spread_by_weights(D("-100"), [D(1)] * 12)
    assert sum(months) == D("-100.00")
    assert months[:8] == [D("-8.33")] * 8 and months[8:] == [D("-8.34")] * 4


def test_tiny_line_never_lands_in_a_zero_weight_month():
    # Version 0.1.0 returned 0.01 in month 1, which has zero weight.
    weights = [D(0), D("9.728"), D(0), D(0), D(0), D("0.065"), D("6.603"), D("8.308"), D(0), D(0), D(0), D("9.868")]
    months = spread_by_weights(D("0.01"), weights)
    assert sum(months) == D("0.01") and months[0] == 0
    assert months[11] == D("0.01")          # the month with the largest share gets the cent


def test_random_lines_stay_within_one_cent_and_keep_their_sign():
    import random
    rng = random.Random(5)
    for _ in range(3000):
        annual = D(str(round(rng.choice([rng.uniform(0, 5e6), rng.uniform(0, 50), rng.uniform(0, 1)]), 2)))
        weights = [D(str(round(rng.choice([0, 0, rng.random() * 10, rng.random()]), 3))) for _ in range(12)]
        if sum(weights) <= 0:
            continue
        months = spread_by_weights(annual, weights)
        assert sum(months) == annual
        for m, w in zip(months, weights):
            assert m >= 0                                         # version 0.1.0 could return -0.01
            assert (m == 0) if w == 0 else True
            assert abs(m - annual * w / sum(weights)) < D("0.01")


@pytest.mark.parametrize("prior,reason", [(None, "no prior-year actuals"),
                                          ([D(0)] * 12, "prior-year total is 0"),
                                          ([D(5), D(-10)] + [D(0)] * 10, "prior-year total is -5")])
def test_seasonal_falls_back_to_even(prior, reason):
    actuals = {} if prior is None else {"X": prior}
    r = spread_line(BudgetLine("X", D("1200"), "seasonal"), actuals, {})
    assert r.used == "even" and r.fell_back and r.reason == reason
    assert r.months == [D("100.00")] * 12


def test_profile_spread_and_missing_profile():
    profiles = {"q": [D(0), D(0), D(1)] * 4}
    r = spread_line(BudgetLine("X", D("400"), "profile", "q"), {}, profiles)
    assert r.used == "profile:q" and not r.fell_back
    assert r.months[2] == D("100.00") and r.months[0] == D("0.00")
    r2 = spread_line(BudgetLine("X", D("400"), "profile", "nope"), {}, profiles)
    assert r2.used == "even" and "not found" in r2.reason


def test_unknown_method_is_error(tmp_path):
    f = tmp_path / "b.csv"
    f.write_text("line,annual_amount,method\nX,100,weekly\n")
    with pytest.raises(ValueError, match="method"):
        read_budget(f)
    assert main(["spread", str(f), "--out", str(tmp_path)]) == 1


def test_cli_end_to_end(tmp_path):
    rc = main(["spread", str(EX / "budget.csv"), "--actuals", str(EX / "prior_actuals.csv"),
               "--profiles", str(EX / "profiles.csv"), "--out", str(tmp_path)])
    assert rc == 0
    with open(EX / "budget.csv", newline="") as f:
        annual = {r["line"]: D(r["annual_amount"]) for r in csv.DictReader(f)}
    with open(tmp_path / "monthly_budget.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        assert sum(D(r[f"m{i:02d}"]) for i in range(1, 13)) == annual[r["line"]].quantize(D("0.01"))
    with open(tmp_path / "fallbacks.csv", newline="") as f:
        fb = {r["line"] for r in csv.DictReader(f)}
    assert fb == {"Travel", "New Product Line", "Training"}

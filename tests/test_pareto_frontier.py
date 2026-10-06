"""Data-free tests for the ranking Pareto columns (#241), in dashboard/backend/app/routers/rankings.py.

Every fixture is built here: no database, no HTTP client and no reads from `data/`, so CI runs the
same command a developer runs:

    pixi run -e dashboard test-invariants

`_pareto_flags` is the frontier itself. `GET /rankings` ranks rows by `expected_events` *before*
calling it and filters on the flag afterwards, so three things are invariants of the served
columns: what the flag means (a flagged row is dominated by nothing), that the function neither
reorders nor rewrites the rows it flags (the ranks are already assigned), and that the dict it
operates on is exactly the `RankingRowOut` contract.

Domination is on the two axes the endpoint exposes, `observed_rate_per_1000` and `exposure`, and is
*strict*: a row is dropped from the frontier only when another row is at least equal on both axes
and strictly better on one. Ties therefore stay, which is why the function compares row identity
rather than row equality.
"""

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard" / "backend"))
from app.routers.rankings import _pareto_flags  # noqa: E402
from app.schemas import RankingRowOut  # noqa: E402

# The axes `_pareto_flags` compares, and the key it writes.
RATE = "observed_rate_per_1000"
EXPOSURE = "exposure"
FLAG = "pareto"


def row(rate, exposure, **overrides):
    """One ranking row in the shape the endpoint builds, before the flag is written."""
    built = {
        "level": "city",
        "sg_uf": "AC",
        "cd_municipio": "110004",
        "nm_municipio": "Município",
        "service": None,
        "measure": "service_event_equivalents",
        EXPOSURE: int(exposure),
        RATE: float(rate),
        "predicted_rate_per_1000": float(rate),
        "expected_events": float(rate) / 1000.0 * float(exposure),
        "rank": 0,
        FLAG: False,
    }
    built.update(overrides)
    return built


def ranked(pairs):
    """Rows for `(rate, exposure)` pairs, ranked by expected events the way the endpoint ranks."""
    rows = [row(rate, exposure, cd_municipio=f"11{index:04d}") for index, (rate, exposure) in enumerate(pairs)]
    rows.sort(key=lambda candidate: candidate["expected_events"], reverse=True)
    for rank, candidate in enumerate(rows, start=1):
        candidate["rank"] = rank
    return rows


def dominates(other, candidate) -> bool:
    """The definition the frontier is graded against, written out independently of the module."""
    return (
        other[RATE] >= candidate[RATE]
        and other[EXPOSURE] >= candidate[EXPOSURE]
        and (other[RATE] > candidate[RATE] or other[EXPOSURE] > candidate[EXPOSURE])
    )


def random_pairs(seed, count=40):
    """Ties, zeros and repeats are drawn on purpose: the coarse grid makes them frequent."""
    rng = random.Random(seed)
    return [(rng.choice([0.0, 0.5, 1.0, 1.0, 2.5, 7.25]), rng.choice([0, 1, 100, 100, 5_000])) for _ in range(count)]


class FlagMeaningTests(unittest.TestCase):
    def test_every_row_gets_a_boolean_flag(self):
        rows = ranked(random_pairs(seed=1))
        _pareto_flags(rows)
        self.assertTrue(all(isinstance(candidate[FLAG], bool) for candidate in rows))

    def test_a_flagged_row_is_dominated_by_nothing(self):
        for seed in range(12):
            with self.subTest(seed=seed):
                rows = ranked(random_pairs(seed=seed))
                _pareto_flags(rows)
                for candidate in rows:
                    if not candidate[FLAG]:
                        continue
                    dominators = [other for other in rows if other is not candidate and dominates(other, candidate)]
                    self.assertEqual(dominators, [], f"frontier row {candidate[RATE]}/{candidate[EXPOSURE]} is dominated")

    def test_an_unflagged_row_is_dominated_by_something(self):
        for seed in range(12):
            with self.subTest(seed=seed):
                rows = ranked(random_pairs(seed=seed))
                _pareto_flags(rows)
                for candidate in rows:
                    if candidate[FLAG]:
                        continue
                    self.assertTrue(
                        any(other is not candidate and dominates(other, candidate) for other in rows),
                        f"row {candidate[RATE]}/{candidate[EXPOSURE]} was dropped without a dominator",
                    )

    def test_the_frontier_is_never_empty(self):
        for seed in range(12):
            with self.subTest(seed=seed):
                rows = ranked(random_pairs(seed=seed))
                _pareto_flags(rows)
                # `pareto=true` returning nothing would read as "no municipality is worth attention".
                self.assertTrue(any(candidate[FLAG] for candidate in rows))

    def test_the_maximum_on_either_axis_is_on_the_frontier(self):
        for seed in range(12):
            with self.subTest(seed=seed):
                rows = ranked(random_pairs(seed=seed))
                _pareto_flags(rows)
                for axis in (RATE, EXPOSURE):
                    best = max(candidate[axis] for candidate in rows)
                    leaders = [candidate for candidate in rows if candidate[axis] == best]
                    self.assertTrue(any(candidate[FLAG] for candidate in leaders), f"no row with the highest {axis} survived")


class TieAndEdgeTests(unittest.TestCase):
    def test_equal_rows_both_stay_on_the_frontier(self):
        """Neither of two identical rows strictly dominates the other, so both are reported.

        The function skips `other is candidate`, not `other == candidate`: two distinct
        municipalities with the same rate and exposure are equal dicts apart from their code, and
        comparing by equality rather than identity would silently drop one of them.
        """
        rows = ranked([(1.0, 100), (1.0, 100), (1.0, 100)])
        _pareto_flags(rows)
        self.assertEqual([candidate[FLAG] for candidate in rows], [True, True, True])

    def test_rows_equal_on_every_key_both_stay(self):
        rows = [row(1.0, 100), row(1.0, 100)]
        self.assertEqual(rows[0], rows[1])  # equal dicts, distinct objects
        _pareto_flags(rows)
        self.assertEqual([candidate[FLAG] for candidate in rows], [True, True])

    def test_a_single_row_is_its_own_frontier(self):
        rows = ranked([(0.0, 0)])
        _pareto_flags(rows)
        self.assertTrue(rows[0][FLAG])

    def test_an_empty_ranking_is_accepted(self):
        rows = []
        _pareto_flags(rows)
        self.assertEqual(rows, [])

    def test_a_zero_row_is_dominated_by_any_positive_row(self):
        rows = ranked([(0.0, 0), (1.0, 100)])
        _pareto_flags(rows)
        flags = {candidate[RATE]: candidate[FLAG] for candidate in rows}
        self.assertEqual(flags, {1.0: True, 0.0: False})

    def test_one_axis_each_keeps_both_rows(self):
        """A high rate on few beneficiaries and a low rate on many are both on the frontier."""
        rows = ranked([(9.0, 10), (0.5, 50_000)])
        _pareto_flags(rows)
        self.assertTrue(all(candidate[FLAG] for candidate in rows))

    def test_adding_a_dominated_row_changes_no_other_flag(self):
        pairs = random_pairs(seed=7, count=20)
        base = ranked(pairs)
        _pareto_flags(base)
        before = {candidate["cd_municipio"]: candidate[FLAG] for candidate in base}

        worst_rate = min(candidate[RATE] for candidate in base)
        worst_exposure = min(candidate[EXPOSURE] for candidate in base)
        extended = ranked([*pairs, (worst_rate / 2 if worst_rate else 0.0, max(worst_exposure - 1, 0))])
        _pareto_flags(extended)
        after = {candidate["cd_municipio"]: candidate[FLAG] for candidate in extended}

        for code, flag in before.items():
            self.assertEqual(after[code], flag, f"{code} changed when a dominated row was added")


class ColumnContractTests(unittest.TestCase):
    def test_the_flag_is_the_only_key_touched_and_the_order_is_kept(self):
        """The endpoint assigns `rank` before flagging, so flagging must not reorder or rewrite."""
        rows = ranked(random_pairs(seed=3))
        snapshot = [dict(candidate) for candidate in rows]
        _pareto_flags(rows)

        self.assertEqual(len(rows), len(snapshot))
        for candidate, original in zip(rows, snapshot):
            changed = {key for key in original if candidate[key] != original[key]}
            self.assertLessEqual(changed, {FLAG}, f"flagging rewrote {changed - {FLAG}}")
        self.assertEqual([candidate["rank"] for candidate in rows], list(range(1, len(rows) + 1)))

    def test_the_row_dict_is_exactly_the_served_contract(self):
        rows = ranked([(1.0, 100), (2.0, 50)])
        _pareto_flags(rows)
        for candidate in rows:
            self.assertEqual(set(candidate), set(RankingRowOut.model_fields), "the row dict and the response model disagree")
            served = RankingRowOut(**candidate)
            self.assertIs(served.pareto, candidate[FLAG])
            self.assertIsInstance(served.exposure, int)

    def test_a_state_level_row_still_satisfies_the_contract(self):
        rows = ranked([(1.0, 100)])
        rows[0].update(level="state", cd_municipio=None, nm_municipio=None)
        _pareto_flags(rows)
        self.assertEqual(set(rows[0]), set(RankingRowOut.model_fields))
        self.assertIsNone(RankingRowOut(**rows[0]).cd_municipio)

    def test_a_missing_predicted_rate_is_served_as_null(self):
        """`predicted_rate_per_1000` is None when no row in the group carries a prediction."""
        rows = ranked([(1.0, 100)])
        rows[0]["predicted_rate_per_1000"] = None
        _pareto_flags(rows)
        self.assertIsNone(RankingRowOut(**rows[0]).predicted_rate_per_1000)
        self.assertTrue(rows[0][FLAG], "a row without a prediction still belongs on the observed frontier")


if __name__ == "__main__":
    unittest.main()

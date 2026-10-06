"""Data-free tests for the per-service opportunity ranking module (#236).

Every fixture is built here, so no test reads `data/`, `outputs/` or the network and CI can run
the same command a developer runs:

    pixi run test-ranking

`EndToEndTests` runs `build` and `main` over a temporary repository it writes those same synthetic
fixtures into, so the end-to-end path is covered without reading or writing the project tree.
"""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "business"))
import ranking as rk  # noqa: E402


# What `git` has in the committed summary, so a test can tell "left alone" from "rewritten".
COMMITTED_SUMMARY_SENTINEL = "# the committed summary, exactly as git has it\n"


def write_synthetic_repo(root: Path, provider_name_collision=False, damage_base=False) -> Path:
    """A temporary repository holding exactly the inputs `ranking.build` reads.

    Every file goes at the path the module resolves from `--repo`, so `main` can run end to end
    without reading `data/` or `outputs/`. The committed summary is seeded with a sentinel, which
    is how the tests below tell a run that left it alone from one that rewrote it.
    """
    base = rk._synthetic_base()
    if damage_base:
        # One damaged row, the silent-loss case: a groupby sum would skip it and leave a total
        # that still looks complete.
        base.loc[base.index[0], "predicted_expected_events"] = np.nan
    network = rk._synthetic_network()
    if provider_name_collision:
        # The module never carries a provider name into the ranking frame, so the only way to get
        # one into the rendered CSV from outside is a name that collides with a value the output
        # already carries -- here, the provider's own CD_CNES. That collision is what the guard is
        # a backstop for, and it is the one way to exercise it through `main`.
        network.loc[0, rk.PROVIDER_NAME_COLUMN] = "2001"
    for relative, frame in (
        (rk.PREDICTION_BASE_REL, base),
        (rk.PLAN_ROWS_REL, rk._synthetic_plan_rows()),
        (rk.NETWORK_REL, network),
    ):
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(destination, index=False)
    for relative, payload in (
        (rk.NETWORK_GATES_REL, {"gate": "network_gates", "verdict": "BLOCK"}),
        (rk.GATES_CONFIG_REL, {"network_semantics": {"share_sum_tolerance": 0.01}}),
    ):
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(payload), encoding="utf-8")
    summary = root / rk.SUMMARY_OUT_REL
    summary.parent.mkdir(parents=True, exist_ok=True)
    summary.write_text(COMMITTED_SUMMARY_SENTINEL, encoding="utf-8")
    return root


def scope_frame(values, scope="breast_imaging"):
    """A minimal ranking input: one scope, one entity per value, ids ordered as given."""
    return pd.DataFrame(
        {
            "service": [scope] * len(values),
            "entity_id": [f"e{index:02d}" for index in range(len(values))],
            rk.RANKING_KEY: [float(value) for value in values],
        }
    )


class RankingCoreTests(unittest.TestCase):
    """`add_ranking_columns`: the ordering, the cumulative share and the Pareto prefix."""

    def test_orders_by_expected_potential_descending(self):
        ranked = rk.add_ranking_columns(scope_frame([5.0, 50.0, 15.0, 30.0]), ["service"])
        self.assertEqual(ranked["rank"].tolist(), [1, 2, 3, 4])
        self.assertEqual(ranked["entity_id"].tolist(), ["e01", "e03", "e02", "e00"])

    def test_cumulative_reaches_exactly_100_at_the_last_entity(self):
        ranked = rk.add_ranking_columns(scope_frame([50.0, 30.0, 15.0, 5.0]), ["service"])
        cumulative = ranked["cumulative_potential_pct"].to_numpy(dtype=float)
        np.testing.assert_allclose(cumulative, [50.0, 80.0, 95.0, 100.0])
        # Exactly, not approximately: the last entity is pinned.
        self.assertEqual(float(cumulative[-1]), 100.0)

    def test_cumulative_reaches_100_exactly_on_values_that_do_not_sum_cleanly(self):
        # Thirds in binary floating point: the cumulative sum and the total disagree in the last
        # bits, which is the case the pin exists for.
        ranked = rk.add_ranking_columns(scope_frame([1 / 3, 1 / 3, 1 / 3]), ["service"])
        self.assertEqual(float(ranked["cumulative_potential_pct"].iloc[-1]), 100.0)

    def test_pareto_includes_the_entity_that_crosses_80_percent(self):
        # 50/30/15/5: rank 2 lands on exactly 80%, so the shortest prefix reaching 80% is {1, 2}.
        ranked = rk.add_ranking_columns(scope_frame([50.0, 30.0, 15.0, 5.0]), ["service"])
        self.assertEqual(ranked["is_top_80pct_pareto"].tolist(), [True, True, False, False])

    def test_pareto_extends_until_80_percent_is_actually_reached(self):
        # 50/25/25: the prefix only reaches 80% at the third entity, so all three are flagged.
        ranked = rk.add_ranking_columns(scope_frame([50.0, 25.0, 25.0]), ["service"])
        self.assertEqual(ranked["is_top_80pct_pareto"].tolist(), [True, True, True])

    def test_pareto_can_be_a_single_entity(self):
        ranked = rk.add_ranking_columns(scope_frame([90.0, 10.0]), ["service"])
        self.assertEqual(ranked["is_top_80pct_pareto"].tolist(), [True, False])

    def test_zero_entities_do_not_join_the_pareto_prefix(self):
        ranked = rk.add_ranking_columns(scope_frame([100.0, 0.0, 0.0]), ["service"])
        self.assertEqual(ranked["is_top_80pct_pareto"].tolist(), [True, False, False])

    def test_a_scope_with_no_potential_has_no_concentration(self):
        ranked = rk.add_ranking_columns(scope_frame([0.0, 0.0]), ["service"])
        self.assertTrue(ranked["cumulative_potential_pct"].isna().all())
        self.assertFalse(ranked["is_top_80pct_pareto"].any())

    def test_ties_break_deterministically_on_the_entity_id(self):
        first = rk.add_ranking_columns(scope_frame([10.0, 10.0, 10.0]), ["service"])
        shuffled = rk.add_ranking_columns(
            scope_frame([10.0, 10.0, 10.0]).iloc[::-1].reset_index(drop=True), ["service"]
        )
        self.assertEqual(first["entity_id"].tolist(), ["e00", "e01", "e02"])
        self.assertEqual(first["entity_id"].tolist(), shuffled["entity_id"].tolist())

    def test_each_scope_is_ranked_independently(self):
        frame = pd.concat(
            [
                scope_frame([50.0, 30.0, 20.0], "breast_imaging"),
                scope_frame([9.0, 1.0], "radiotherapy"),
            ],
            ignore_index=True,
        )
        ranked = rk.add_ranking_columns(frame, ["service"])
        for service in ("breast_imaging", "radiotherapy"):
            block = ranked.loc[ranked["service"] == service].sort_values("rank")
            self.assertEqual(block["rank"].tolist(), list(range(1, len(block) + 1)))
            self.assertEqual(float(block["cumulative_potential_pct"].iloc[-1]), 100.0)

    def test_a_non_finite_potential_is_refused(self):
        # `sum` and `cumsum` both skip a null, so such a row would vanish from the cumulative
        # share while the scope still ended at a tidy 100%. It has to fail instead.
        for value in (np.nan, np.inf, -1.0):
            with self.subTest(value=value):
                frame = scope_frame([50.0, 50.0])
                frame.loc[1, rk.RANKING_KEY] = value
                with self.assertRaises(ValueError):
                    rk.add_ranking_columns(frame, ["service"])

    def test_the_100_percent_pin_is_guarded_not_assumed(self):
        # The pin only ever absorbs float noise. With the tolerance set below any possible drift,
        # the guard must fire rather than silently overwrite a real disagreement.
        frame = scope_frame([50.0, 30.0, 20.0])
        with unittest.mock.patch.object(rk, "CUMULATIVE_ATOL", -1.0):
            with self.assertRaises(ValueError):
                rk.add_ranking_columns(frame, ["service"])


class MunicipalityRankingTests(unittest.TestCase):
    """The one grain at which observed values are measurements."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.ranked = rk.rank_municipalities(self.base)

    def test_output_is_on_schema(self):
        self.assertEqual(list(self.ranked.columns), rk.OUTPUT_COLUMNS)

    def test_one_row_per_service_and_municipality(self):
        self.assertFalse(self.ranked.duplicated(subset=["service", "entity_id"]).any())

    def test_observed_values_are_carried(self):
        self.assertTrue(self.ranked["observed_grain_match"].all())
        self.assertTrue(self.ranked["observed_claim_count"].notna().all())
        self.assertTrue(self.ranked["observed_omitted_reason"].isna().all())

    def test_observed_aggregate_is_labelled_as_derived(self):
        # A sum of measurements is not itself a single measurement.
        self.assertTrue(self.ranked["observed_evidence_type"].eq("OBSERVED_DERIVED").all())
        self.assertIn("OBSERVED_DERIVED", rk.scoring.EVIDENCE_TYPES)

    def test_benchmark_gap_is_observed_minus_expected(self):
        events = self.ranked["observed_claim_count"] - self.ranked["expected_events"]
        np.testing.assert_allclose(
            self.ranked["utilization_benchmark_gap_events"].to_numpy(dtype=float),
            events.to_numpy(dtype=float),
        )

    def test_rate_gap_is_rebuilt_from_the_entity_rates_not_summed(self):
        rebuilt = self.ranked["observed_rate_per_1000"] - self.ranked["expected_rate_per_1000"]
        np.testing.assert_allclose(
            self.ranked["utilization_benchmark_gap_rate_per_1000"].to_numpy(dtype=float),
            rebuilt.to_numpy(dtype=float),
        )

    def test_dispersion_range_is_the_comonotone_sum_of_its_rows(self):
        rows = self.base.loc[
            (self.base["service"] == "breast_imaging")
            & (self.base["municipality_code"] == "110001")
        ]
        expected_low = float(
            (
                rows["dispersion_low_rate_per_1000"] / 1000.0
                * rows["exposure_active_beneficiaries"]
            ).sum()
        )
        entity = self.ranked.loc[
            (self.ranked["service"] == "breast_imaging") & (self.ranked["entity_id"] == "110001")
        ].iloc[0]
        self.assertAlmostEqual(float(entity["dispersion_low_events"]), expected_low)

    def test_dispersion_range_is_labelled_a_range_everywhere(self):
        self.assertTrue(self.ranked["dispersion_label"].eq("model_dispersion_range").all())

    def test_expected_potential_is_conserved_per_service(self):
        source = self.base.groupby("service")["predicted_expected_events"].sum()
        ranked = self.ranked.groupby("service")["expected_events"].sum()
        for service, total in source.items():
            self.assertAlmostEqual(float(ranked[service]), float(total), places=9)

    def test_quality_flags_follow_the_underlying_rows(self):
        flagged = self.ranked.loc[
            (self.ranked["service"] == "radiotherapy") & (self.ranked["entity_id"] == "120004")
        ].iloc[0]
        self.assertIn(rk.FLAG_OUT_OF_SUPPORT, flagged["quality_flags"])
        self.assertIn(rk.FLAG_FALLBACK_TABLE_MEAN, flagged["quality_flags"])
        clean = self.ranked.loc[
            (self.ranked["service"] == "radiotherapy") & (self.ranked["entity_id"] == "110002")
        ].iloc[0]
        self.assertNotIn(rk.FLAG_OUT_OF_SUPPORT, clean["quality_flags"])


class PlanRankingTests(unittest.TestCase):
    """Post-stratified, so no observed value is reportable at this grain."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.plan_rows = rk._synthetic_plan_rows()
        self.ranked = rk.rank_plans(self.plan_rows, self.base)

    def test_output_is_on_schema(self):
        self.assertEqual(list(self.ranked.columns), rk.OUTPUT_COLUMNS)

    def test_one_row_per_service_and_plan(self):
        self.assertFalse(self.ranked.duplicated(subset=["service", "entity_id"]).any())

    def test_every_observed_column_is_empty(self):
        self.assertFalse(self.ranked["observed_grain_match"].any())
        for column in rk.OBSERVED_COLUMNS:
            self.assertTrue(
                self.ranked[column].isna().all(), f"{column} leaked into the plan ranking"
            )

    def test_the_omission_is_explained_on_every_row(self):
        self.assertTrue(self.ranked["observed_omitted_reason"].notna().all())
        self.assertIn("no plan axis", self.ranked["observed_omitted_reason"].iloc[0])

    def test_benchmark_gap_is_empty_because_observed_is(self):
        # The gap is observed - expected, so it cannot survive where observed does not.
        self.assertTrue(self.ranked["utilization_benchmark_gap_events"].isna().all())
        self.assertTrue(self.ranked["utilization_benchmark_gap_rate_per_1000"].isna().all())

    def test_evidence_type_is_post_stratified(self):
        self.assertTrue(self.ranked["expected_evidence_type"].eq("POST_STRATIFIED").all())

    def test_a_plan_spanning_two_states_reports_multi(self):
        spanning = self.ranked.loc[
            (self.ranked["service"] == "breast_imaging") & (self.ranked["entity_id"] == "0001/111")
        ].iloc[0]
        self.assertEqual(spanning["state"], "MULTI")

    def test_the_plan_layer_inherits_the_canonical_stratum_range(self):
        scored = self.ranked.loc[self.ranked["expected_events"] > 0]
        self.assertTrue(scored["dispersion_low_events"].notna().all())
        self.assertTrue(scored["dispersion_high_events"].notna().all())

    def test_expected_potential_is_conserved_per_service(self):
        source = self.plan_rows.groupby("category")["predicted_expected_events"].sum()
        ranked = self.ranked.groupby("service")["expected_events"].sum()
        for service, total in source.items():
            self.assertAlmostEqual(float(ranked[service]), float(total), places=9)

    def test_a_stratum_with_no_canonical_range_is_flagged_not_borrowed(self):
        base = self.base.loc[
            ~(
                (self.base["split"] == "sealed_holdout")
                & (self.base["state"] == "AC")
                & (self.base["service"] == "breast_imaging")
            )
        ]
        ranked = rk.rank_plans(self.plan_rows, base)
        affected = ranked.loc[
            (ranked["service"] == "breast_imaging")
            & (ranked["dispersion_range_missing_events_share"] > 0)
        ]
        self.assertFalse(affected.empty)
        self.assertTrue(
            affected["quality_flags"].str.contains(rk.FLAG_DISPERSION_UNAVAILABLE).all()
        )


class ProviderRankingTests(unittest.TestCase):
    """Local to one municipality, declared shares only, identifiers only."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.plan_rows = rk._synthetic_plan_rows()
        self.network = rk._synthetic_network()
        self.ranked = rk.rank_providers(
            self.plan_rows, self.network, self.base, gate_verdict="BLOCK"
        )

    def test_output_is_on_schema(self):
        self.assertEqual(list(self.ranked.columns), rk.OUTPUT_COLUMNS)

    def test_the_scope_is_one_municipality_not_the_region(self):
        self.assertTrue(self.ranked["ranking_scope"].eq(rk.SCOPE_SERVICE_MUNICIPALITY).all())
        self.assertTrue(self.ranked["scope_municipality_code"].notna().all())

    def test_cumulative_is_a_share_of_the_local_scope(self):
        scopes = 0
        for (service, municipality), group in self.ranked.groupby(
            ["service", "scope_municipality_code"]
        ):
            ordered = group.sort_values("rank")
            self.assertEqual(ordered["rank"].tolist(), list(range(1, len(ordered) + 1)))
            if float(ordered["expected_events"].sum()) <= 0:
                # A scope with no potential has no concentration to describe.
                self.assertTrue(ordered["cumulative_potential_pct"].isna().all())
                continue
            scopes += 1
            self.assertEqual(
                float(ordered["cumulative_potential_pct"].iloc[-1]),
                100.0,
                f"{service}/{municipality} does not reach 100% inside its own scope",
            )
        self.assertGreater(scopes, 0, "no local scope carried any potential to check")

    def test_only_declared_cells_are_ranked(self):
        # Plan 0002/222 declares a zero share everywhere, so its provider (2004) never appears.
        self.assertEqual(set(self.ranked["entity_id"]), {"2001", "2002", "2003", "2005", "2006"})
        self.assertNotIn("2004", set(self.ranked["entity_id"]))

    def test_a_float_formatted_cnes_is_still_an_identifier(self):
        # The #207 extraction writes CD_CNES as a float ("2005.0"); an identifier must not carry
        # a decimal tail into the ranking.
        self.assertIn("2005", set(self.ranked["entity_id"]))
        self.assertFalse(self.ranked["entity_id"].astype(str).str.endswith(".0").any())

    def test_a_cell_complete_within_the_gate_tolerance_is_not_flagged_incomplete(self):
        # 60% + 39.5% = 0.995, which the #207 gate counts among its full_share_cells.
        near_full = self.ranked.loc[self.ranked["entity_id"] == "2005"].iloc[0]
        self.assertNotIn(rk.FLAG_INCOMPLETE_DECLARED_SHARE, near_full["quality_flags"])

    def test_a_stricter_tolerance_does_flag_that_cell(self):
        stricter = rk.rank_providers(
            self.plan_rows, self.network, self.base, gate_verdict="BLOCK", share_sum_tolerance=0.0
        )
        near_full = stricter.loc[stricter["entity_id"] == "2005"].iloc[0]
        self.assertIn(rk.FLAG_INCOMPLETE_DECLARED_SHARE, near_full["quality_flags"])

    def test_the_tolerance_comes_from_the_committed_gate_config(self):
        self.assertAlmostEqual(rk.load_share_sum_tolerance(), 0.01)

    def test_a_repeated_export_row_does_not_double_a_share(self):
        # HOSPITAL ALPHA appears twice in the export at 70%; the allocation must stay at 70%.
        local = self.ranked.loc[
            (self.ranked["service"] == "breast_imaging")
            & (self.ranked["scope_municipality_code"] == "110001")
        ].sort_values("rank")
        np.testing.assert_allclose(local["expected_events"].to_numpy(dtype=float), [4.2, 1.8])

    def test_allocation_is_labelled_a_scenario(self):
        self.assertTrue(self.ranked["expected_evidence_type"].eq("SCENARIO_ALLOCATED").all())

    def test_every_observed_column_is_empty(self):
        self.assertFalse(self.ranked["observed_grain_match"].any())
        for column in rk.OBSERVED_COLUMNS:
            self.assertTrue(
                self.ranked[column].isna().all(), f"{column} leaked into the provider ranking"
            )

    def test_the_gate_verdict_is_carried_on_every_row(self):
        self.assertTrue(self.ranked["network_gate_verdict"].eq("BLOCK").all())
        self.assertTrue(self.ranked["quality_flags"].str.contains(rk.FLAG_NETWORK_GATE_BLOCK).all())

    def test_an_incompletely_declared_cell_is_flagged(self):
        partial = self.ranked.loc[self.ranked["entity_id"] == "2003"].iloc[0]
        self.assertIn(rk.FLAG_INCOMPLETE_DECLARED_SHARE, partial["quality_flags"])
        full = self.ranked.loc[self.ranked["entity_id"] == "2001"].iloc[0]
        self.assertNotIn(rk.FLAG_INCOMPLETE_DECLARED_SHARE, full["quality_flags"])

    def test_no_provider_name_is_carried(self):
        self.assertTrue(self.ranked["entity_label"].isna().all())
        rendered = self.ranked.to_csv(index=False)
        for name in self.network[rk.PROVIDER_NAME_COLUMN]:
            self.assertNotIn(str(name), rendered)

    def test_the_name_guard_refuses_a_leak(self):
        with self.assertRaises(ValueError):
            rk.assert_no_provider_names("rank,id\n1,HOSPITAL ALPHA\n", ["HOSPITAL ALPHA"])

    def test_an_empty_network_yields_an_empty_ranking_not_a_crash(self):
        empty = self.network.iloc[0:0]
        ranked = rk.rank_providers(self.plan_rows, empty, self.base)
        self.assertTrue(ranked.empty)
        self.assertEqual(list(ranked.columns), rk.OUTPUT_COLUMNS)


class NoCompositeScoreTests(unittest.TestCase):
    """The ban on a composite cross-service score has to hold structurally."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.frames = {rk.ENTITY_MUNICIPALITY: rk.rank_municipalities(self.base)}

    def test_the_real_output_passes(self):
        rk.assert_no_composite_cross_service_score(self.frames)

    def test_every_row_names_one_modeled_service(self):
        services = set(self.frames[rk.ENTITY_MUNICIPALITY]["service"])
        self.assertTrue(services <= set(rk.SERVICES))

    def test_a_pooled_service_bucket_is_refused(self):
        pooled = self.frames[rk.ENTITY_MUNICIPALITY].copy()
        pooled.loc[pooled.index[0], "service"] = "all_services"
        with self.assertRaises(ValueError):
            rk.assert_no_composite_cross_service_score({rk.ENTITY_MUNICIPALITY: pooled})

    def test_a_row_with_no_service_is_refused(self):
        orphaned = self.frames[rk.ENTITY_MUNICIPALITY].copy()
        orphaned.loc[orphaned.index[0], "service"] = None
        with self.assertRaises(ValueError):
            rk.assert_no_composite_cross_service_score({rk.ENTITY_MUNICIPALITY: orphaned})

    def test_a_column_that_reads_as_a_composite_score_is_refused(self):
        for name in (
            "composite_potential",
            "score_across_services",
            "cross_service_rank",
            "overall_score",
            "opportunity_score",
        ):
            with self.subTest(column=name):
                scored = self.frames[rk.ENTITY_MUNICIPALITY].copy()
                scored[name] = 1.0
                with self.assertRaises(ValueError):
                    rk.assert_no_composite_cross_service_score({rk.ENTITY_MUNICIPALITY: scored})

    def test_a_rolled_up_duplicate_entity_row_is_refused(self):
        doubled = pd.concat(
            [self.frames[rk.ENTITY_MUNICIPALITY], self.frames[rk.ENTITY_MUNICIPALITY].iloc[:1]],
            ignore_index=True,
        )
        with self.assertRaises(ValueError):
            rk.assert_no_composite_cross_service_score({rk.ENTITY_MUNICIPALITY: doubled})

    def test_no_output_column_sums_exposure_across_services(self):
        # Exposure repeats across the five services, so a cross-service exposure total would
        # count the same beneficiaries five times. Within one service it must match the source.
        ranked = self.frames[rk.ENTITY_MUNICIPALITY]
        source = self.base.groupby("service")["exposure_active_beneficiaries"].sum()
        got = ranked.groupby("service")["exposure_active_beneficiaries"].sum()
        for service, total in source.items():
            self.assertAlmostEqual(float(got[service]), float(total), places=6)


class ObservedGrainDisciplineTests(unittest.TestCase):
    """Observed columns are populated only where the ranking grain matches the measurement."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.plan_rows = rk._synthetic_plan_rows()
        self.frames = {
            rk.ENTITY_MUNICIPALITY: rk.rank_municipalities(self.base),
            rk.ENTITY_PLAN: rk.rank_plans(self.plan_rows, self.base),
            rk.ENTITY_PROVIDER: rk.rank_providers(
                self.plan_rows, rk._synthetic_network(), self.base, gate_verdict="BLOCK"
            ),
        }

    def test_the_real_output_passes(self):
        rk.assert_observed_grain_discipline(self.frames)

    def test_only_the_municipality_is_at_the_observed_grain(self):
        self.assertEqual(rk.OBSERVED_GRAIN_ENTITIES, frozenset({rk.ENTITY_MUNICIPALITY}))

    def test_an_observed_value_off_grain_is_refused(self):
        for entity_type in (rk.ENTITY_PLAN, rk.ENTITY_PROVIDER):
            for column in rk.OBSERVED_COLUMNS:
                with self.subTest(entity_type=entity_type, column=column):
                    leaked = self.frames[entity_type].copy()
                    leaked.loc[leaked.index[0], column] = 1.0
                    with self.assertRaises(ValueError):
                        rk.assert_observed_grain_discipline({entity_type: leaked})

    def test_a_missing_observed_value_on_grain_is_refused(self):
        blanked = self.frames[rk.ENTITY_MUNICIPALITY].copy()
        blanked.loc[blanked.index[0], "observed_claim_count"] = None
        with self.assertRaises(ValueError):
            rk.assert_observed_grain_discipline({rk.ENTITY_MUNICIPALITY: blanked})

    def test_a_missing_rate_on_grain_is_refused_only_where_exposure_supports_one(self):
        frame = self.frames[rk.ENTITY_MUNICIPALITY].copy()
        frame.loc[frame.index[0], "observed_rate_per_1000"] = None
        with self.assertRaises(ValueError):
            rk.assert_observed_grain_discipline({rk.ENTITY_MUNICIPALITY: frame})

    def test_a_municipality_with_no_beneficiaries_reports_a_count_but_no_rate(self):
        # Zero exposure means zero denominator: the claim count is still a measurement, the rate
        # is not, and the gate must not demand one.
        base = self.base.copy()
        empty = (base["service"] == "breast_imaging") & (base["municipality_code"] == "120004")
        base.loc[empty, "exposure_active_beneficiaries"] = 0.0
        base.loc[empty, "observed_claim_count"] = 0.0
        base.loc[empty, "predicted_expected_events"] = 0.0
        ranked = rk.rank_municipalities(base)
        rk.assert_observed_grain_discipline({rk.ENTITY_MUNICIPALITY: ranked})
        row = ranked.loc[
            (ranked["service"] == "breast_imaging") & (ranked["entity_id"] == "120004")
        ].iloc[0]
        self.assertEqual(float(row["observed_claim_count"]), 0.0)
        self.assertTrue(pd.isna(row["observed_rate_per_1000"]))

    def test_an_inverted_benchmark_gap_is_refused(self):
        # `observed - expected` is the prediction base's own sign convention; an inverted gap
        # would read as a surplus where there is a shortfall.
        gap_columns = (
            "utilization_benchmark_gap_events",
            "utilization_benchmark_gap_rate_per_1000",
        )
        for column in gap_columns:
            with self.subTest(column=column):
                flipped = self.frames[rk.ENTITY_MUNICIPALITY].copy()
                flipped[column] = -flipped[column]
                with self.assertRaises(ValueError):
                    rk.assert_observed_grain_discipline({rk.ENTITY_MUNICIPALITY: flipped})

    def test_an_unexplained_omission_is_refused(self):
        silent = self.frames[rk.ENTITY_PLAN].copy()
        silent["observed_omitted_reason"] = None
        with self.assertRaises(ValueError):
            rk.assert_observed_grain_discipline({rk.ENTITY_PLAN: silent})


class IntegrityGateTests(unittest.TestCase):
    """`assert_ranking_integrity` must fail on a broken ranking, not wave it through."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.ranked = rk.rank_municipalities(self.base)

    def test_the_real_output_passes(self):
        rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: self.ranked})

    def test_a_truncated_ranking_is_refused(self):
        imaging = self.ranked.loc[self.ranked["service"] == "breast_imaging"]
        truncated = imaging.sort_values("rank").iloc[:2]
        with self.assertRaises(ValueError):
            rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: truncated})

    def test_an_out_of_order_ranking_is_refused(self):
        scrambled = self.ranked.copy()
        block = scrambled["service"] == "breast_imaging"
        scrambled.loc[block, "rank"] = scrambled.loc[block, "rank"].to_numpy()[::-1]
        with self.assertRaises(ValueError):
            rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: scrambled})

    def test_a_pareto_flag_that_is_not_a_prefix_is_refused(self):
        broken = self.ranked.copy()
        target = (broken["service"] == "breast_imaging") & (broken["rank"] == broken["rank"].max())
        broken.loc[target, "is_top_80pct_pareto"] = True
        with self.assertRaises(ValueError):
            rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: broken})

    def test_a_pareto_prefix_short_of_80_percent_is_refused(self):
        broken = self.ranked.copy()
        block = broken["service"] == "breast_imaging"
        broken.loc[block, "is_top_80pct_pareto"] = False
        broken.loc[block & (broken["rank"] == 1), "is_top_80pct_pareto"] = True
        with self.assertRaises(ValueError):
            rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: broken})

    def test_a_conservation_break_is_refused(self):
        broken = self.ranked.copy()
        broken.loc[broken.index[0], "expected_events"] = 999.0
        with self.assertRaises(ValueError):
            rk.assert_potential_is_conserved({rk.ENTITY_MUNICIPALITY: broken}, self.base)


class CanonicalDispersionTests(unittest.TestCase):
    """The stratum range the plan and provider layers inherit comes from the sealed rows."""

    def setUp(self):
        self.base = rk._synthetic_base()

    def test_one_range_per_stratum(self):
        canonical = rk.canonical_stratum_dispersion(self.base)
        self.assertFalse(canonical.duplicated(subset=list(rk.BASE_STRATUM_KEYS)).any())

    def test_the_range_comes_from_the_sealed_rows(self):
        canonical = rk.canonical_stratum_dispersion(self.base)
        sealed = self.base.loc[self.base["split"] == "sealed_holdout"]
        merged = canonical.merge(
            sealed.drop_duplicates(subset=list(rk.BASE_STRATUM_KEYS)),
            on=list(rk.BASE_STRATUM_KEYS),
        )
        np.testing.assert_allclose(
            merged["_stratum_low_rate"].to_numpy(dtype=float),
            merged["dispersion_low_rate_per_1000"].to_numpy(dtype=float),
        )

    def test_a_base_without_sealed_rows_is_refused(self):
        development_only = self.base.loc[self.base["split"] != "sealed_holdout"]
        with self.assertRaises(ValueError):
            rk.canonical_stratum_dispersion(development_only)

    def test_an_ambiguous_stratum_range_is_refused(self):
        ambiguous = self.base.copy()
        sealed = ambiguous.index[ambiguous["split"] == "sealed_holdout"]
        ambiguous.loc[sealed[0], "dispersion_low_rate_per_1000"] = 999.0
        with self.assertRaises(ValueError):
            rk.canonical_stratum_dispersion(ambiguous)


class SummaryTests(unittest.TestCase):
    """The committed summary carries counts and ids only, and never a provider row."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.plan_rows = rk._synthetic_plan_rows()
        self.network = rk._synthetic_network()
        self.frames = {
            rk.ENTITY_MUNICIPALITY: rk.rank_municipalities(self.base),
            rk.ENTITY_PLAN: rk.rank_plans(self.plan_rows, self.base),
            rk.ENTITY_PROVIDER: rk.rank_providers(
                self.plan_rows, self.network, self.base, gate_verdict="BLOCK"
            ),
        }
        self.summary = rk.render_summary(self.frames, "BLOCK")

    def test_it_states_that_no_composite_score_is_produced(self):
        self.assertIn("No composite cross-service score", self.summary)

    def test_it_carries_no_provider_name(self):
        for name in self.network[rk.PROVIDER_NAME_COLUMN]:
            self.assertNotIn(str(name), self.summary)

    def test_it_lists_no_individual_provider(self):
        for provider in self.frames[rk.ENTITY_PROVIDER]["entity_id"]:
            self.assertNotIn(f"| {provider} ", self.summary)

    def test_it_reports_the_gate_verdict(self):
        self.assertIn("BLOCK", self.summary)

    def test_table_rows_keep_their_column_count(self):
        # `quality_flags` joins with `|`, so an unescaped cell would split one row into extra
        # columns and shift every column after it.
        for block in self.summary.split("\n\n"):
            lines = [line for line in block.splitlines() if line.startswith("|")]
            if len(lines) < 2:
                continue
            width = lines[0].count("|")
            for line in lines:
                self.assertEqual(
                    line.count("|") - line.count("\\|"),
                    width,
                    f"row has a different column count than its header:\n{line}",
                )

    def test_a_flag_separator_is_escaped(self):
        self.assertIn("\\|", self.summary)


class SourceGrainTests(unittest.TestCase):
    """A damaged source row is refused at its own grain, before a groupby sum absorbs it."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.plan_rows = rk._synthetic_plan_rows()
        self.network = rk._synthetic_network()

    def damaged_base(self, column, value):
        damaged = self.base.copy()
        damaged.loc[damaged.index[0], column] = value
        return damaged

    def test_a_nan_in_the_prediction_base_is_refused(self):
        with self.assertRaises(ValueError):
            rk.rank_municipalities(self.damaged_base("predicted_expected_events", np.nan))

    def test_a_negative_row_in_the_prediction_base_is_refused(self):
        with self.assertRaises(ValueError):
            rk.rank_municipalities(self.damaged_base("predicted_expected_events", -5.0))

    def test_an_infinite_row_in_the_prediction_base_is_refused(self):
        with self.assertRaises(ValueError):
            rk.rank_municipalities(self.damaged_base("predicted_expected_events", np.inf))

    def test_the_observed_count_is_checked_at_the_source_grain_too(self):
        # The observed total is the benchmark gap's left-hand side, so it loses a row just as
        # silently as the ranking key does.
        with self.assertRaises(ValueError):
            rk.rank_municipalities(self.damaged_base("observed_claim_count", np.nan))

    def test_the_entity_level_check_alone_would_not_have_caught_it(self):
        # Why this check cannot live where it was: the municipality total of a frame with one NaN
        # row is finite and positive, so nothing downstream of the aggregation sees a problem.
        damaged = self.damaged_base("predicted_expected_events", np.nan)
        row = self.base.loc[self.base.index[0]]
        group = damaged.loc[
            (damaged["service"] == row["service"])
            & (damaged["municipality_code"] == row["municipality_code"])
        ]
        total = group["predicted_expected_events"].sum()
        self.assertTrue(np.isfinite(total))

    def test_a_nan_in_the_plan_rows_is_refused(self):
        damaged = self.plan_rows.copy()
        damaged.loc[damaged.index[0], "predicted_expected_events"] = np.nan
        with self.assertRaises(ValueError):
            rk.rank_plans(damaged, self.base)

    def test_a_nan_in_the_plan_rows_is_refused_by_the_provider_layer_as_well(self):
        damaged = self.plan_rows.copy()
        damaged.loc[damaged.index[0], "predicted_expected_events"] = np.nan
        with self.assertRaises(ValueError):
            rk.rank_providers(damaged, self.network, self.base)

    def test_the_error_names_the_column_it_refused(self):
        with self.assertRaises(ValueError) as raised:
            rk.rank_municipalities(self.damaged_base("predicted_expected_events", np.nan))
        self.assertIn("predicted_expected_events", str(raised.exception))


class ParetoRuleTests(unittest.TestCase):
    """`is_top_80pct_pareto` is checked against the rule, not only where it is already raised."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.ranked = rk.rank_municipalities(self.base)

    def test_a_scope_with_nothing_flagged_is_refused(self):
        # A scope that carries potential always has at least its first entity in the prefix.
        unflagged = self.ranked.copy()
        unflagged.loc[unflagged["service"] == "breast_imaging", "is_top_80pct_pareto"] = False
        with self.assertRaises(ValueError):
            rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: unflagged})

    def test_a_prefix_one_entity_too_long_is_refused(self):
        overlong = self.ranked.copy()
        third = (overlong["service"] == "breast_imaging") & (overlong["rank"] == 3)
        overlong.loc[third, "is_top_80pct_pareto"] = True
        with self.assertRaises(ValueError):
            rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: overlong})

    def test_the_failure_names_the_ranks_that_disagree(self):
        unflagged = self.ranked.copy()
        unflagged.loc[unflagged["service"] == "breast_imaging", "is_top_80pct_pareto"] = False
        with self.assertRaises(ValueError) as raised:
            rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: unflagged})
        self.assertIn("is_top_80pct_pareto", str(raised.exception))

    def test_a_scope_with_no_potential_may_flag_nothing(self):
        # The zero-total scope is the one case where an empty prefix is correct: there is no
        # concentration to describe.
        zero = self.ranked.loc[self.ranked["service"] == "other_procedural"]
        self.assertFalse(zero["is_top_80pct_pareto"].any())
        rk.assert_ranking_integrity({rk.ENTITY_MUNICIPALITY: zero})


class ProviderConservationTests(unittest.TestCase):
    """The provider allocation is conserved against the plan cells and the declared shares."""

    def setUp(self):
        self.base = rk._synthetic_base()
        self.plan_rows = rk._synthetic_plan_rows()
        self.network = rk._synthetic_network()
        self.ranked = rk.rank_providers(self.plan_rows, self.network, self.base, "BLOCK")
        self.frames = {rk.ENTITY_PROVIDER: self.ranked}

    def test_the_real_allocation_passes(self):
        rk.assert_potential_is_conserved(self.frames, self.base, self.plan_rows, self.network)

    def test_the_source_total_matches_the_ranking_service_by_service(self):
        source = rk.provider_potential_from_cells(self.plan_rows, self.network)
        ranked = self.ranked.groupby("service")["expected_events"].sum()
        for service, total in source.items():
            self.assertAlmostEqual(float(ranked.get(service, 0.0)), float(total), places=6)

    def test_a_doubled_provider_total_is_refused(self):
        doubled = self.ranked.copy()
        doubled.loc[doubled.index[0], "expected_events"] *= 2.0
        with self.assertRaises(ValueError):
            rk.assert_potential_is_conserved(
                {rk.ENTITY_PROVIDER: doubled}, self.base, self.plan_rows, self.network
            )

    def test_a_dropped_provider_row_is_refused(self):
        dropped = self.ranked.iloc[1:]
        with self.assertRaises(ValueError):
            rk.assert_potential_is_conserved(
                {rk.ENTITY_PROVIDER: dropped}, self.base, self.plan_rows, self.network
            )

    def test_the_source_total_is_one_row_per_cell_not_one_per_provider(self):
        # The point of the check: the source side never expands a cell, so an expansion that
        # repeats one shows up here as a disagreement rather than cancelling out.
        source = rk.provider_potential_from_cells(self.plan_rows, self.network)
        self.assertEqual(sorted(source.index), sorted(set(self.ranked["service"])))

    def test_it_is_skipped_rather_than_guessed_without_the_network(self):
        rk.assert_potential_is_conserved(self.frames, self.base, self.plan_rows, None)


class GateVerdictTests(unittest.TestCase):
    """The #207 verdict fails closed: the provider layer is not built without it."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        (self.root / rk.NETWORK_GATES_REL).parent.mkdir(parents=True, exist_ok=True)

    def write_gates(self, payload):
        (self.root / rk.NETWORK_GATES_REL).write_text(json.dumps(payload), encoding="utf-8")

    def test_the_verdict_is_read(self):
        self.write_gates({"gate": "network_gates", "verdict": "BLOCK"})
        self.assertEqual(rk.load_gate_verdict(self.root), "BLOCK")

    def test_a_missing_file_is_refused(self):
        with self.assertRaises(rk.RankingInputError):
            rk.load_gate_verdict(self.root)

    def test_a_file_without_a_verdict_is_refused(self):
        self.write_gates({"gate": "network_gates"})
        with self.assertRaises(rk.RankingInputError):
            rk.load_gate_verdict(self.root)

    def test_an_empty_verdict_is_refused(self):
        self.write_gates({"gate": "network_gates", "verdict": "  "})
        with self.assertRaises(rk.RankingInputError):
            rk.load_gate_verdict(self.root)

    def test_the_refusal_names_the_command_that_produces_the_file(self):
        with self.assertRaises(rk.RankingInputError) as raised:
            rk.load_gate_verdict(self.root)
        self.assertIn("network-gates", str(raised.exception))


class SummaryCaveatTests(unittest.TestCase):
    """The summary says where the ranking is thin, and what the dispersion flag does not mean."""

    def leaning_frame(self):
        # Make the largest breast_imaging municipality rest on the table-mean fallback, which is
        # the situation the committed summary is actually in.
        base = rk._synthetic_base()
        leaning = (base["service"] == "breast_imaging") & (base["municipality_code"] == "110001")
        base.loc[leaning, "fallback_level"] = rk.scoring.FALLBACK_TABLE_MEAN
        return rk.rank_municipalities(base)

    def test_a_service_leaning_on_the_fallback_gets_a_caveat_line(self):
        lines = rk._fallback_caveat_lines(self.leaning_frame())
        self.assertEqual(len(lines), 1)
        self.assertIn("breast_imaging", lines[0])
        self.assertIn("table-mean fallback", lines[0])

    def test_the_caveat_names_the_entities_and_their_share(self):
        line = rk._fallback_caveat_lines(self.leaning_frame())[0]
        self.assertIn("CITY 110001", line)
        self.assertIn("rank 1", line)
        self.assertIn("50%", line)

    def test_the_caveat_reaches_the_top_of_the_summary(self):
        summary = rk.render_summary({rk.ENTITY_MUNICIPALITY: self.leaning_frame()})
        self.assertIn("Read the ranking with this in mind", summary)
        self.assertLess(summary.index("table-mean fallback"), summary.index("## municipality"))

    def test_a_ranking_that_does_not_lean_on_the_fallback_gets_no_caveat(self):
        ranked = rk.rank_municipalities(rk._synthetic_base())
        self.assertEqual(rk._fallback_caveat_lines(ranked), [])

    def test_the_dispersion_flag_is_explained_as_a_difference_not_an_error(self):
        summary = rk.render_summary({rk.ENTITY_MUNICIPALITY: self.leaning_frame()})
        self.assertIn("not a predictive", summary)
        self.assertIn("not a", summary.split("observed_outside_dispersion_range")[1][:400])

    def test_a_skipped_provider_layer_is_reported_as_skipped(self):
        summary = rk.render_summary({rk.ENTITY_MUNICIPALITY: self.leaning_frame()})
        self.assertIn("Provider ranking: not built in this run.", summary)


class EndToEndTests(unittest.TestCase):
    """`build` and `main` over a temporary repository of synthetic CSVs.

    These pin what the pure functions cannot show: what is on disk after a run, and what is not
    on disk after a run a gate rejected.
    """

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)

    def run_main(self, *extra):
        """`main` with its printed output captured, so a failing test reads cleanly."""
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = rk.main(["--repo", str(self.root), *extra])
        return code, stream.getvalue()

    def ranking_outputs(self):
        return {
            "municipality": self.root / rk.MUNICIPALITY_OUT_REL,
            "plan": self.root / rk.PLAN_OUT_REL,
            "provider": self.root / rk.PROVIDER_OUT_REL,
        }

    def assert_nothing_was_written(self):
        for name, path in self.ranking_outputs().items():
            self.assertFalse(path.exists(), f"the {name} ranking was written by a rejected build")
        self.assertEqual(
            (self.root / rk.SUMMARY_OUT_REL).read_text(encoding="utf-8"),
            COMMITTED_SUMMARY_SENTINEL,
            "a rejected build rewrote the committed summary",
        )

    def test_a_full_build_writes_every_ranking_and_the_summary(self):
        write_synthetic_repo(self.root)
        code, _ = self.run_main()
        self.assertEqual(code, 0)
        for name, path in self.ranking_outputs().items():
            self.assertTrue(path.exists(), f"the {name} ranking was not written")
            self.assertEqual(list(pd.read_csv(path).columns), rk.OUTPUT_COLUMNS)
        summary = (self.root / rk.SUMMARY_OUT_REL).read_text(encoding="utf-8")
        self.assertIn("No composite cross-service score", summary)
        self.assertIn("BLOCK", summary)

    def test_the_provider_file_written_is_the_text_the_guard_checked(self):
        write_synthetic_repo(self.root)
        result = rk.build(self.root)
        self.run_main()
        # `newline=""` so the comparison is byte for byte: the guard checked this exact text.
        with open(self.root / rk.PROVIDER_OUT_REL, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.read(), result.provider_csv)

    def test_a_leaked_provider_name_is_refused_before_anything_is_written(self):
        write_synthetic_repo(self.root, provider_name_collision=True)
        with self.assertRaises(ValueError):
            self.run_main()
        self.assert_nothing_was_written()

    def test_a_damaged_source_row_is_refused_before_anything_is_written(self):
        write_synthetic_repo(self.root, damage_base=True)
        with self.assertRaises(ValueError):
            self.run_main()
        self.assert_nothing_was_written()

    def test_a_missing_network_gate_file_is_refused_before_anything_is_written(self):
        write_synthetic_repo(self.root)
        (self.root / rk.NETWORK_GATES_REL).unlink()
        with self.assertRaises(rk.RankingInputError):
            self.run_main()
        self.assert_nothing_was_written()

    def test_a_missing_network_gate_file_does_not_block_a_municipality_only_run(self):
        write_synthetic_repo(self.root)
        (self.root / rk.NETWORK_GATES_REL).unlink()
        code, _ = self.run_main("--skip-plans", "--skip-providers")
        self.assertEqual(code, 0)
        self.assertTrue((self.root / rk.MUNICIPALITY_OUT_REL).exists())

    def test_a_missing_plan_input_is_refused_unless_both_layers_are_skipped(self):
        write_synthetic_repo(self.root)
        (self.root / rk.PLAN_ROWS_REL).unlink()
        with self.assertRaises(rk.RankingInputError):
            self.run_main()
        self.assert_nothing_was_written()
        code, _ = self.run_main("--skip-plans", "--skip-providers")
        self.assertEqual(code, 0)

    def test_a_partial_run_does_not_rewrite_the_committed_summary(self):
        write_synthetic_repo(self.root)
        code, output = self.run_main("--skip-plans", "--skip-providers")
        self.assertEqual(code, 0)
        self.assertEqual(
            (self.root / rk.SUMMARY_OUT_REL).read_text(encoding="utf-8"),
            COMMITTED_SUMMARY_SENTINEL,
        )
        self.assertIn("[summary] skipped", output)
        self.assertTrue((self.root / rk.MUNICIPALITY_OUT_REL).exists())
        self.assertFalse((self.root / rk.PLAN_OUT_REL).exists())

    def test_a_partial_run_writes_a_summary_where_it_is_pointed(self):
        write_synthetic_repo(self.root)
        elsewhere = self.root / "partial_summary.md"
        code, _ = self.run_main("--skip-providers", "--summary-out", str(elsewhere))
        self.assertEqual(code, 0)
        self.assertIn("not built in this run", elsewhere.read_text(encoding="utf-8"))
        self.assertEqual(
            (self.root / rk.SUMMARY_OUT_REL).read_text(encoding="utf-8"),
            COMMITTED_SUMMARY_SENTINEL,
        )

    def test_the_build_result_carries_no_provider_csv_when_the_layer_is_skipped(self):
        write_synthetic_repo(self.root)
        result = rk.build(self.root, skip_providers=True)
        self.assertIsNone(result.provider_csv)
        self.assertIsNone(result.gate_verdict)
        self.assertNotIn(rk.ENTITY_PROVIDER, result.frames)

    def test_the_inputs_are_left_exactly_as_they_were_found(self):
        # The frozen model's prediction base and the #206 and #207 inputs are read-only here.
        write_synthetic_repo(self.root)
        before = {
            relative: (self.root / relative).read_bytes()
            for relative in (rk.PREDICTION_BASE_REL, rk.PLAN_ROWS_REL, rk.NETWORK_REL)
        }
        self.run_main()
        for relative, content in before.items():
            self.assertEqual((self.root / relative).read_bytes(), content, f"{relative} changed")


class SelfcheckTests(unittest.TestCase):
    def test_module_selfcheck_passes(self):
        rk._selfcheck()


if __name__ == "__main__":
    unittest.main()

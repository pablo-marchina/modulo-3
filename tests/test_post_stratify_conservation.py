"""Data-free tests for the plan x city post-stratification module (#206).

Every fixture is built here, so no test reads `data/`, `outputs/` or the network and CI can run
the same command a developer runs:

    pixi run test-post-stratify
"""

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "business"))
import post_stratify_plan_potential as ps  # noqa: E402

EXPOSURE = ps.EXPOSURE_COLUMN


def synthetic_census() -> pd.DataFrame:
    """Aggregate census cells with one row per missing-key reason, one double, and clean cells."""
    return pd.DataFrame(
        [
            ("110001", "AC", "000701", "111", "40-49", "Feminino", 100.0),
            ("110001", "AC", "000701", "222", "40-49", "Feminino", 50.0),
            ("120002", "RO", "000703", "444", "70+", "Masculino", 40.0),
            # missing operator
            ("120002", "RO", None, "555", "50-59", "Feminino", 25.0),
            # missing plan
            ("130003", "AM", "000704", None, "60-69", "Masculino", 15.0),
            # missing age (harmonized Unknown)
            ("130003", "AM", "000705", "666", ps.AGE_UNKNOWN, "Feminino", 30.0),
            # missing sex (out of domain)
            ("140004", "PA", "000706", "777", "40-49", "X", 20.0),
            # two reasons at once (operator + plan)
            ("140004", "PA", None, None, "<40", "Masculino", 10.0),
        ],
        columns=[
            "CD_MUNICIPIO",
            "SG_UF",
            "CD_OPERADORA",
            "CD_PLANO",
            "age_bucket",
            "SEXO",
            EXPOSURE,
        ],
    )


def synthetic_table(states=("AC", "RO", "AM", "PA")):
    return ps._synthetic_rate_table(states, ps.SERVICES, ps.AGE_BUCKETS, ps.SEX_LEVELS)


def scored_frame(census=None, states=("AC", "RO", "AM", "PA")):
    census = synthetic_census() if census is None else census
    table = synthetic_table(states)
    tagged = ps.impute_missing_keys(ps.classify_missing_keys(census))
    profile = ps.build_profile_frame(tagged, ps.SERVICES)
    return tagged, ps.score_plan_rows(profile, table)


def write_fixture_zip(zips_dir: Path, state: str = "AC") -> str:
    """A one-state ICB zip whose CSV carries `NM_RAZAO_SOCIAL`; returns the provider name."""
    provider_name = "OPERADORA FICTICIA LTDA"
    lines = [
        "ID_CMPT_MOVEL;CD_OPERADORA;NM_RAZAO_SOCIAL;SG_UF;CD_MUNICIPIO;TP_SEXO;"
        "DE_FAIXA_ETARIA;CD_PLANO;COBERTURA_ASSIST_PLAN;QT_BENEFICIARIO_ATIVO",
        f"2025-07;000701;{provider_name};{state};110001;F;40 a 44 anos;111;"
        "Médico-hospitalar;100",
        f"2025-07;000702;OUTRA OPERADORA LTDA;{state};110001;M;50 a 54 anos;222;"
        "Médico-hospitalar;60",
        f"2025-07;000703;TERCEIRA OPERADORA LTDA;{state};110001;F;10 a 14 anos;333;"
        "Odontológico;999",
    ]
    payload = ("\n".join(lines) + "\n").encode("utf-8-sig")
    with zipfile.ZipFile(zips_dir / f"pda-024-icb-{state}-2025_07.zip", "w") as archive:
        archive.writestr(f"pda-024-icb-{state}-2025_07.csv", payload)
    return provider_name


def write_null_key_fixture_zip(zips_dir: Path) -> None:
    """A one-state zip whose six rows each drop exactly one key, including null geography."""
    header = (
        "ID_CMPT_MOVEL;CD_OPERADORA;SG_UF;CD_MUNICIPIO;TP_SEXO;DE_FAIXA_ETARIA;"
        "CD_PLANO;COBERTURA_ASSIST_PLAN;QT_BENEFICIARIO_ATIVO"
    )
    rows = [
        "2025-07;;AC;110001;F;40 a 44 anos;111;Médico-hospitalar;100",  # null operator
        "2025-07;000701;AC;110001;;40 a 44 anos;111;Médico-hospitalar;50",  # null sex
        "2025-07;000701;AC;110001;M;40 a 44 anos;;Médico-hospitalar;25",  # null plan
        "2025-07;000701;AC;110001;F;;111;Médico-hospitalar;10",  # null age
        "2025-07;000701;AC;;F;40 a 44 anos;111;Médico-hospitalar;5",  # null municipality
        "2025-07;000701;;110001;F;40 a 44 anos;111;Médico-hospitalar;3",  # null state
    ]
    payload = ("\n".join([header, *rows]) + "\n").encode("utf-8-sig")
    with zipfile.ZipFile(zips_dir / "pda-024-icb-AC-2025_07.zip", "w") as archive:
        archive.writestr("pda-024-icb-AC-2025_07.csv", payload)


def write_age_band_fixture_zip(zips_dir: Path, band: str) -> None:
    """A one-state zip with a single medical row carrying the given raw `DE_FAIXA_ETARIA`."""
    header = (
        "ID_CMPT_MOVEL;CD_OPERADORA;SG_UF;CD_MUNICIPIO;TP_SEXO;DE_FAIXA_ETARIA;"
        "CD_PLANO;COBERTURA_ASSIST_PLAN;QT_BENEFICIARIO_ATIVO"
    )
    row = f"2025-07;000701;AC;110001;F;{band};111;Médico-hospitalar;100"
    payload = ("\n".join([header, row]) + "\n").encode("utf-8-sig")
    with zipfile.ZipFile(zips_dir / "pda-024-icb-AC-2025_07.zip", "w") as archive:
        archive.writestr("pda-024-icb-AC-2025_07.csv", payload)


def one_cell_census(state: str, sex: str, age: str = "40-49") -> pd.DataFrame:
    """A single complete-or-imputable census cell at the aggregate grain."""
    return pd.DataFrame(
        [("990001", state, "000701", "111", age, sex, 10.0)],
        columns=[
            "CD_MUNICIPIO",
            "SG_UF",
            "CD_OPERADORA",
            "CD_PLANO",
            "age_bucket",
            "SEXO",
            EXPOSURE,
        ],
    )


class MissingKeyTests(unittest.TestCase):
    def test_missing_keys_are_classified_by_reason(self):
        classified = ps.classify_missing_keys(synthetic_census())
        self.assertEqual(int(classified["missing_operator"].sum()), 2)
        self.assertEqual(int(classified["missing_plan"].sum()), 2)
        self.assertEqual(int(classified["missing_age"].sum()), 1)
        self.assertEqual(int(classified["missing_sex"].sum()), 1)

    def test_imputation_leaves_no_null_key_and_tags_every_reason(self):
        tagged = ps.impute_missing_keys(ps.classify_missing_keys(synthetic_census()))
        keys = ["CD_OPERADORA", "CD_PLANO", "age_bucket", "SEXO"]
        self.assertFalse(tagged[keys].isna().any().any())
        self.assertIn(
            "missing_operator|missing_plan", set(tagged["missing_key_reasons"])
        )
        complete = tagged["missing_key_reasons"].eq("")
        self.assertEqual(int(complete.sum()), 3)

    def test_missing_exposure_is_counted_not_dropped(self):
        census = synthetic_census()
        tagged, scored = scored_frame(census)
        missing = ps.missing_key_table(tagged).set_index("reason")
        scope = len(census)
        self.assertEqual(
            int(missing.loc["complete", "n_cells"])
            + int(missing.loc["distinct_missing", "n_cells"]),
            scope,
        )
        # A cell failing two keys counts under both reason rows, once under distinct_missing.
        self.assertEqual(int(missing.loc["distinct_missing", "n_cells"]), 5)
        self.assertEqual(int(missing.loc["missing_operator", "n_cells"]), 2)
        # Every census cell survives into every service: exposure is repeated, never dropped.
        self.assertAlmostEqual(
            float(scored[EXPOSURE].sum()),
            float(census[EXPOSURE].sum()) * len(ps.SERVICES),
        )


class ConservationTests(unittest.TestCase):
    def test_conservation_holds_for_every_profile(self):
        _, scored = scored_frame()
        profile = ps.enforce_conservation(scored)
        self.assertTrue(profile["within_tolerance"].all())
        self.assertLessEqual(
            float(profile["abs_deviation"].max()), ps.CONSERVATION_ATOL
        )
        # One profile per (census cell, service).
        self.assertEqual(
            len(profile), len(scored.groupby(list(ps.PROFILE_KEYS), dropna=False))
        )

    def test_profile_has_a_single_shared_rate(self):
        _, scored = scored_frame()
        rates = scored.groupby(list(ps.PROFILE_KEYS), dropna=False)[
            "predicted_rate_per_1000"
        ].nunique()
        self.assertTrue(rates.eq(1).all())

    def test_allocated_events_equal_rate_times_exposure(self):
        _, scored = scored_frame()
        grouped = scored.groupby(list(ps.PROFILE_KEYS), dropna=False)
        allocated = grouped["predicted_expected_events"].sum()
        target = (
            grouped["predicted_rate_per_1000"].first()
            / ps.scoring.RATE_SCALE
            * grouped[EXPOSURE].sum()
        )
        np.testing.assert_allclose(allocated, target, atol=ps.CONSERVATION_ATOL, rtol=0)

    def test_two_rates_in_one_profile_abort_the_run(self):
        _, scored = scored_frame()
        broken = scored.copy()
        mask = (
            (broken["CD_MUNICIPIO"] == "110001")
            & (broken["category"] == ps.SERVICES[0])
            & (broken["age_bucket"] == "40-49")
            & (broken["SEXO"] == "Feminino")
        )
        first = broken.index[mask][0]
        broken.loc[first, "predicted_rate_per_1000"] += 1000.0
        with self.assertRaises(ValueError) as ctx:
            ps.enforce_conservation(broken)
        self.assertIn("110001", str(ctx.exception))

    def test_a_broken_event_sum_aborts_the_run(self):
        _, scored = scored_frame()
        broken = scored.copy()
        broken.loc[broken.index[0], "predicted_expected_events"] += 1.0
        with self.assertRaises(ValueError):
            ps.enforce_conservation(broken)


class OutputContractTests(unittest.TestCase):
    def test_row_schema_and_assumption_flags(self):
        _, scored = scored_frame()
        self.assertEqual(list(scored.columns), ps.OUTPUT_COLUMNS)
        self.assertTrue(scored["plan_behavior_modeled"].eq(False).all())
        self.assertTrue(
            scored["post_stratification_assumption"]
            .eq(ps.POST_STRATIFICATION_ASSUMPTION)
            .all()
        )
        self.assertTrue(scored["evidence_type"].eq(ps.EVIDENCE_TYPE).all())
        self.assertTrue(
            scored["prediction_origin"].eq(ps.DEFAULT_PREDICTION_ORIGIN).all()
        )

    def test_summary_reports_conservation_and_reconciliation(self):
        tagged, scored = scored_frame()
        census = synthetic_census()
        profile = ps.enforce_conservation(scored)
        summary = ps.aggregate_summary(
            scored,
            profile,
            ps.missing_key_table(tagged),
            tagged,
            ("AC", "RO", "AM", "PA"),
        )
        self.assertTrue(summary["missing_reconciliation"]["reconciles"])
        self.assertLessEqual(summary["max_abs_deviation"], ps.CONSERVATION_ATOL)
        markdown = ps.render_summary(summary)
        self.assertIn(ps.POST_STRATIFICATION_ASSUMPTION, markdown)
        self.assertIn("PASS", markdown)


class ProviderNameTests(unittest.TestCase):
    def test_census_read_never_carries_the_provider_name_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            zips_dir = Path(tmp)
            provider_name = write_fixture_zip(zips_dir, "AC")
            loaded = ps.load_census(("AC",), ps.REFERENCE_MONTH, zips_dir)
            self.assertNotIn(ps.PROVIDER_NAME_COLUMN, loaded.columns)
            self.assertNotIn(provider_name, loaded.to_csv(index=False))
            # Dental-only row dropped; the two medical rows aggregate to two cells.
            self.assertEqual(len(loaded), 2)
            self.assertAlmostEqual(float(loaded[EXPOSURE].sum()), 160.0)

    def test_guard_rejects_a_leaked_provider_name(self):
        provider_name = "OPERADORA FICTICIA LTDA"
        ps.assert_no_provider_names("clean summary text", [provider_name])
        with self.assertRaises(ValueError):
            ps.assert_no_provider_names(
                f"summary mentioning {provider_name}", [provider_name]
            )

    def test_rendered_summary_has_no_provider_name(self):
        tagged, scored = scored_frame()
        summary = ps.aggregate_summary(
            scored,
            ps.enforce_conservation(scored),
            ps.missing_key_table(tagged),
            tagged,
            ("AC",),
        )
        markdown = ps.render_summary(summary)
        ps.assert_no_provider_names(
            markdown, ["UNIMED SEGUROS SAUDE S/A", "OPERADORA FICTICIA LTDA"]
        )


class CensusFixtureTests(unittest.TestCase):
    def test_dental_only_rows_are_dropped_and_exposure_sums(self):
        with tempfile.TemporaryDirectory() as tmp:
            zips_dir = Path(tmp)
            write_fixture_zip(zips_dir, "AC")
            loaded = ps.load_census(("AC",), ps.REFERENCE_MONTH, zips_dir)
            self.assertAlmostEqual(float(loaded[EXPOSURE].sum()), 160.0)

    def test_wrong_competence_aborts(self):
        with tempfile.TemporaryDirectory() as tmp:
            zips_dir = Path(tmp)
            lines = [
                "ID_CMPT_MOVEL;CD_OPERADORA;SG_UF;CD_MUNICIPIO;TP_SEXO;DE_FAIXA_ETARIA;"
                "CD_PLANO;COBERTURA_ASSIST_PLAN;QT_BENEFICIARIO_ATIVO",
                "2025-06;000701;AC;110001;F;40 a 44 anos;111;Médico-hospitalar;100",
            ]
            payload = ("\n".join(lines) + "\n").encode("utf-8-sig")
            with zipfile.ZipFile(
                zips_dir / "pda-024-icb-AC-2025_07.zip", "w"
            ) as archive:
                archive.writestr("pda-024-icb-AC-2025_07.csv", payload)
            with self.assertRaises(ValueError):
                ps.load_census(("AC",), ps.REFERENCE_MONTH, zips_dir)

    def test_missing_state_zip_aborts(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                ps.load_census(("AC",), ps.REFERENCE_MONTH, Path(tmp))

    def test_null_keys_survive_load_census_and_are_counted_by_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            zips_dir = Path(tmp)
            write_null_key_fixture_zip(zips_dir)
            loaded = ps.load_census(("AC",), ps.REFERENCE_MONTH, zips_dir)
            # `dropna=False` keeps every null-key cell: six rows in, six cells out, none dropped.
            self.assertEqual(len(loaded), 6)
            tagged = ps.impute_missing_keys(ps.classify_missing_keys(loaded))
            missing = ps.missing_key_table(tagged).set_index("reason")
            for reason in (
                "missing_municipality",
                "missing_state",
                "missing_operator",
                "missing_plan",
                "missing_age",
                "missing_sex",
            ):
                self.assertEqual(int(missing.loc[reason, "n_cells"]), 1, reason)
            self.assertEqual(int(missing.loc["distinct_missing", "n_cells"]), 6)
            self.assertEqual(int(missing.loc["complete", "n_cells"]), 0)

    def test_unmapped_age_band_aborts_during_load_census(self):
        with tempfile.TemporaryDirectory() as tmp:
            zips_dir = Path(tmp)
            write_age_band_fixture_zip(zips_dir, "123 a 456 anos")
            with self.assertRaises(ValueError) as ctx:
                ps.load_census(("AC",), ps.REFERENCE_MONTH, zips_dir)
            message = str(ctx.exception)
            self.assertIn("AGE_BAND_HARMONIZATION", message)
            self.assertIn("123 a 456 anos", message)

    def test_null_age_band_is_missing_age_not_an_abort(self):
        with tempfile.TemporaryDirectory() as tmp:
            zips_dir = Path(tmp)
            write_age_band_fixture_zip(zips_dir, "")  # empty field -> null source band
            loaded = ps.load_census(("AC",), ps.REFERENCE_MONTH, zips_dir)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded["age_bucket"].iloc[0], ps.AGE_UNKNOWN)
            tagged = ps.impute_missing_keys(ps.classify_missing_keys(loaded))
            self.assertTrue(bool(tagged["missing_age"].iloc[0]))

    def test_municipality_split_across_states_aborts(self):
        frame = pd.DataFrame(
            [("110001", "AC"), ("110001", "RO")], columns=["CD_MUNICIPIO", "SG_UF"]
        )
        with self.assertRaises(ValueError):
            ps.assert_municipality_single_state(frame)

    def test_one_municipality_one_state_is_accepted(self):
        frame = pd.DataFrame(
            [("110001", "AC"), ("120002", "RO"), ("110001", None)],
            columns=["CD_MUNICIPIO", "SG_UF"],
        )
        ps.assert_municipality_single_state(frame)  # null state excluded, no raise


class CoveragePlanKeyTests(unittest.TestCase):
    """Section 3 counts the card key `(CD_OPERADORA, CD_PLANO)`, not `CD_PLANO` alone."""

    def test_helper_counts_pairs_when_plan_codes_repeat_across_operators(self):
        scored = pd.DataFrame(
            [
                ("breast_imaging", "000701", "111"),
                (
                    "breast_imaging",
                    "000702",
                    "111",
                ),  # same plan code, different operator
                ("breast_imaging", "000702", "111"),  # duplicate pair
                ("breast_imaging", "000701", "222"),
            ],
            columns=["category", "CD_OPERADORA", "CD_PLANO"],
        )
        counts = ps.count_plan_keys_by_category(scored)
        self.assertEqual(int(counts.loc["breast_imaging"]), 3)  # 3 distinct pairs
        self.assertEqual(
            int(scored["CD_PLANO"].nunique()), 2
        )  # the old definition would say 2
        self.assertEqual(
            int(counts.loc["radiotherapy"]), 0
        )  # absent service present as zero

    def test_coverage_uses_the_pair_not_the_plan_code(self):
        tagged, scored = scored_frame()
        conservation = ps.enforce_conservation(scored)
        summary = ps.aggregate_summary(
            scored,
            conservation,
            ps.missing_key_table(tagged),
            synthetic_census(),
            ("AC", "RO", "AM", "PA"),
            ps.SERVICES,
        )
        pair_count = int(scored.drop_duplicates(["CD_OPERADORA", "CD_PLANO"]).shape[0])
        code_count = int(scored["CD_PLANO"].nunique())
        self.assertNotEqual(
            pair_count, code_count
        )  # the two definitions differ on this fixture
        for record in summary["coverage"]:
            self.assertEqual(int(record["n_plans"]), pair_count, record["category"])


class UnseenStratumTests(unittest.TestCase):
    """The real broken-join tripwire: a complete-key stratum absent from the fitted rate table."""

    def test_complete_key_stratum_absent_from_table_aborts(self):
        table = synthetic_table(("AC",))
        tagged = ps.impute_missing_keys(
            ps.classify_missing_keys(one_cell_census("ZZ", "Feminino"))
        )
        profile = ps.build_profile_frame(tagged, ps.SERVICES)
        with self.assertRaises(ValueError) as ctx:
            ps.score_plan_rows(profile, table)
        self.assertIn("ZZ", str(ctx.exception))
        self.assertIn("rate join is broken", str(ctx.exception))

    def test_assert_supported_strata_is_the_tripwire(self):
        table = synthetic_table(("AC",))
        unseen = ps.impute_missing_keys(
            ps.classify_missing_keys(one_cell_census("ZZ", "Feminino"))
        )
        with self.assertRaises(ValueError):
            ps.assert_supported_strata(
                ps.build_profile_frame(unseen, ps.SERVICES), table
            )
        supported = ps.impute_missing_keys(
            ps.classify_missing_keys(one_cell_census("AC", "Feminino"))
        )
        ps.assert_supported_strata(
            ps.build_profile_frame(supported, ps.SERVICES), table
        )  # supported complete row passes silently

    def test_complete_stratum_with_missing_operator_still_aborts(self):
        # Operator is not a stratum key, so a missing operator does NOT exempt the row: the
        # stratum (SG_UF, category, age, sex) is fully specified and unseen, so it must abort.
        census = one_cell_census("ZZ", "Feminino")
        census.loc[0, "CD_OPERADORA"] = None
        table = synthetic_table(("AC",))
        tagged = ps.impute_missing_keys(ps.classify_missing_keys(census))
        self.assertIn("missing_operator", tagged["missing_key_reasons"].iloc[0])
        self.assertNotIn("missing_state", tagged["missing_key_reasons"].iloc[0])
        profile = ps.build_profile_frame(tagged, ps.SERVICES)
        with self.assertRaises(ValueError) as ctx:
            ps.score_plan_rows(profile, table)
        self.assertIn("ZZ", str(ctx.exception))

    def test_imputed_missing_key_may_fall_back_without_aborting(self):
        table = synthetic_table(("AC",))
        # Sex "X" is out of domain -> tagged missing_sex and imputed, so the unseen stratum is allowed.
        tagged = ps.impute_missing_keys(
            ps.classify_missing_keys(one_cell_census("AC", "X"))
        )
        self.assertIn("missing_sex", tagged["missing_key_reasons"].iloc[0])
        scored = ps.score_plan_rows(ps.build_profile_frame(tagged, ps.SERVICES), table)
        self.assertTrue(
            scored["fallback_level"].eq(ps.scoring.FALLBACK_TABLE_MEAN).all()
        )
        np.testing.assert_allclose(
            scored["predicted_rate_per_1000"].astype(float), table.fallback_rate
        )
        # The fallback still conserves: plans sum to rate x exposure for the imputed profile.
        ps.enforce_conservation(scored)


class SelfcheckTests(unittest.TestCase):
    def test_synthetic_selfcheck_passes(self):
        ps._selfcheck()


if __name__ == "__main__":
    unittest.main()

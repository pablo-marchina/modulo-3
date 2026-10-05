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


class SelfcheckTests(unittest.TestCase):
    def test_synthetic_selfcheck_passes(self):
        ps._selfcheck()


if __name__ == "__main__":
    unittest.main()

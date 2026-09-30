"""Builds the deterministic synthetic fixture used by the API and the tests.

The fixture is deliberately labelled synthetic, covers every North state and age bucket,
and contains no partner-derived field. Regenerate with:

    pixi run -e dashboard python dashboard/backend/app/fixtures/build_synthetic_fixture.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app import domain

OUT_PATH = Path(__file__).with_name("synthetic_202507.json")

MODEL_ID = "stratified_rate_benchmark"
MODEL_VERSION = "202507"
CLUSTER_LABELS = ["Baixa demanda", "Media-baixa", "Media-alta", "Alta demanda"]
TIERS = ["high", "medium", "low"]


def _municipalities() -> list[dict]:
    municipalities = []
    for index, uf in enumerate(domain.NORTH_STATES):
        for slot in (1, 2):
            code = f"9{index:02d}{slot:03d}"
            municipalities.append(
                {
                    "cd_municipio": code,
                    "sg_uf": uf,
                    "nm_municipio": f"Municipio Sintetico {uf}-{slot}",
                }
            )
    return municipalities


def _potential(municipalities: list[dict]) -> list[dict]:
    rows = []
    for m_index, municipality in enumerate(municipalities):
        for s_index, service in enumerate(domain.SERVICES):
            for a_index, age_bucket in enumerate(domain.AGE_BUCKET_ORDER):
                for x_index, sexo in enumerate(domain.SEXES):
                    # Exposure is a property of the (municipality, age, sex) cell and is repeated across
                    # services, exactly as the real V2 table does.
                    exposure = 50 + ((m_index * 37 + a_index * 11 + x_index * 7) * 13) % 4800
                    observed_rate = (0.4 + s_index * 0.35 + a_index * 0.12)
                    claim_count = int(round(exposure * observed_rate / 1000))
                    observed = round(claim_count / exposure * 1000, 6)
                    predicted = round(0.6 + s_index * 0.4 + a_index * 0.15 + (m_index % 3) * 0.05, 6)
                    rows.append(
                        {
                            "cd_municipio": municipality["cd_municipio"],
                            "sg_uf": municipality["sg_uf"],
                            "nm_municipio": municipality["nm_municipio"],
                            "category": service,
                            "age_bucket": age_bucket,
                            "sexo": sexo,
                            "exposure": exposure,
                            "claim_count": claim_count,
                            "observed_rate_per_1000": observed,
                            "predicted_rate_per_1000": predicted,
                            "predicted_expected_events": round(predicted / 1000 * exposure, 6),
                            "observed_evidence_type": "OBSERVED",
                            "predicted_evidence_type": "MODEL_PREDICTED",
                            "prediction_origin": "OOF_DEVELOPMENT",
                            "model_id": MODEL_ID,
                            "model_version": MODEL_VERSION,
                            "training_support_n": 20 + (m_index + s_index) % 40,
                            "training_support_exposure": float(exposure * 3),
                            "fallback_level": None,
                            "out_of_support_flag": False,
                            "dispersion_low": round(predicted * 0.8, 6),
                            "dispersion_high": round(predicted * 1.2, 6),
                        }
                    )
    return rows


def _segments(municipalities: list[dict]) -> list[dict]:
    segments = []
    for index, municipality in enumerate(municipalities):
        cluster_id = index % len(CLUSTER_LABELS)
        segments.append(
            {
                "cd_municipio": municipality["cd_municipio"],
                "sg_uf": municipality["sg_uf"],
                "cluster_id": cluster_id,
                "cluster_label": CLUSTER_LABELS[cluster_id],
                "feature_vector": {
                    "municipality_index": index,
                    "mean_observed_rate_per_1000": round(0.6 + cluster_id * 0.3, 6),
                },
                "exposure": 5000 + index * 250,
            }
        )
    return segments


def _plan_city(municipalities: list[dict]) -> list[dict]:
    plans = []
    for index, municipality in enumerate(municipalities[:6]):
        plans.append(
            {
                "cd_municipio": municipality["cd_municipio"],
                "sg_uf": municipality["sg_uf"],
                "nm_municipio": municipality["nm_municipio"],
                "tier": TIERS[index % len(TIERS)],
                "score": round(1.0 - index * 0.1, 6),
                "rank": index + 1,
                "recommended_service": domain.SERVICES[index % len(domain.SERVICES)],
                "rationale": "Synthetic prioritisation for frontend development.",
                "model_id": MODEL_ID,
            }
        )
    return plans


def build() -> dict:
    municipalities = _municipalities()
    return {
        "synthetic": True,
        "period": {
            "period_code": "202507",
            "label": "July 2025 (synthetic)",
            "reference_month": "2025-07-01",
            "source": "synthetic",
            "is_current": True,
        },
        "municipalities": municipalities,
        "potential": _potential(municipalities),
        "segments": _segments(municipalities),
        "plan_city": _plan_city(municipalities),
    }


def main() -> None:
    OUT_PATH.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT_PATH}")


if __name__ == "__main__":
    main()

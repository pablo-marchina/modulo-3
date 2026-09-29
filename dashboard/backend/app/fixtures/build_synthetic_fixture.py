"""Builds the deterministic synthetic fixture served from Day 2.

The fixture is deliberately labelled synthetic and contains no partner-derived
field. Regenerate with: pixi run -e dashboard python dashboard/backend/app/fixtures/build_synthetic_fixture.py
"""

import json
from pathlib import Path

OUT_PATH = Path(__file__).with_name("synthetic_202507.json")

UFS = ["AC", "AM", "PA"]
SERVICES = [
    "biopsy_diagnostic",
    "breast_imaging",
    "hormonal_targeted_therapy",
    "other_procedural",
    "radiotherapy",
]
AGE_BUCKETS = ["<40", "40-49", "50-59", "60-69"]
SEXES = ["Feminino", "Masculino"]
CLUSTER_LABELS = ["Baixa demanda", "Media-baixa", "Media-alta", "Alta demanda"]
TIERS = ["high", "medium", "low"]


def _municipalities() -> list[dict]:
    return [
        {
            "cd_municipio": f"9{index + 1:05d}",
            "sg_uf": UFS[index % len(UFS)],
            "nm_municipio": f"Municipio Sintetico {UFS[index % len(UFS)]}-{index + 1}",
        }
        for index in range(12)
    ]


def _potential(municipalities: list[dict]) -> list[dict]:
    rows = []
    for m_index, municipality in enumerate(municipalities):
        for s_index, service in enumerate(SERVICES):
            for a_index, age_bucket in enumerate(AGE_BUCKETS):
                for x_index, sexo in enumerate(SEXES):
                    exposure = 50 + ((m_index * 37 + s_index * 11 + a_index * 7 + x_index * 3) * 13) % 4800
                    base_rate = 0.4 + s_index * 0.35 + a_index * 0.12
                    claim_count = int(round(exposure * base_rate / 1000))
                    observed = round(claim_count / exposure * 1000, 6)
                    predicted = round(observed * (0.9 + 0.02 * ((m_index + s_index) % 5)), 6)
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
                            "evidence_type": "observed" if claim_count else "proxy",
                            "model_id": "stratified_rate_benchmark",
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
                "recommended_service": SERVICES[index % len(SERVICES)],
                "rationale": "Synthetic prioritisation for frontend development.",
                "model_id": "stratified_rate_benchmark",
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

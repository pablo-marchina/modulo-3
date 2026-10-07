import csv
import io
from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from app import art7, domain, gates, planstrat
from app.config import Settings
from app.confidentiality import (
    PartnerConfidentialError,
    assert_public_columns,
    assert_public_path,
)
from app.models import Period, PlanMix, Potential
from app.seed import load_fixture, load_model_cards, load_model_cards_bundled

TOTAL_ROWS = len(domain.NORTH_STATES) * 2 * len(domain.SERVICES) * len(domain.AGE_BUCKET_ORDER) * len(domain.SEXES)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_meta_exposes_dimensions(client):
    body = client.get("/meta").json()
    assert set(body["services"]) == set(domain.SERVICES)
    assert body["sexes"] == list(domain.SEXES)
    assert body["age_buckets"] == ["<40", "40-49", "50-59", "60-69", "70+", "Unknown"]
    assert body["ufs"] == list(domain.NORTH_STATES)
    assert body["evidence_types"] == list(domain.EVIDENCE_TYPES)
    assert list(body["prediction_origins"]) == list(domain.PREDICTION_ORIGINS)
    # `gate` stays the #185 release-gate shape for the existing frontend; `gates` adds the layers.
    assert set(body["gate"]) == {"open", "reason", "provisional"}
    assert "operators" not in body and "plans" not in body
    assert body["gates"]["plans"]["status"] in domain.GATE_STATUSES
    assert body["gates"]["plans"]["available"] is True


def test_potential_returns_fixture_rows(client):
    rows = client.get("/potential").json()
    assert len(rows) == TOTAL_ROWS
    assert rows[0]["period_code"] == "202507"
    assert rows[0]["observed_evidence_type"] == "OBSERVED"
    assert rows[0]["predicted_evidence_type"] == "MODEL_PREDICTED"


def test_potential_reports_total_header(client):
    response = client.get("/potential", params={"uf": "AC"})
    assert int(response.headers["X-Total-Count"]) == len(response.json())


def test_cors_exposes_the_total_count_header(client):
    """A browser reads X-Total-Count only when CORS exposes it, which the overview needs."""
    response = client.get(
        "/potential", params={"uf": "AC"}, headers={"Origin": "http://localhost:3000"}
    )
    assert response.headers["X-Total-Count"]
    assert response.headers.get("access-control-expose-headers") == "X-Total-Count"


def test_potential_orders_deterministically(client):
    rows = client.get("/potential", params={"municipality": "900001", "limit": 1000}).json()
    keys = [(row["cd_municipio"], row["category"], row["age_bucket"], row["sexo"]) for row in rows]
    assert keys == sorted(keys)


def test_potential_filters(client):
    rows = client.get(
        "/potential",
        params={
            "period": "202507",
            "uf": "AC",
            "municipality": "900001",
            "service": "breast_imaging",
            "age": "40-49",
            "sex": "Feminino",
        },
    ).json()
    assert rows
    assert {row["sg_uf"] for row in rows} == {"AC"}
    assert {row["cd_municipio"] for row in rows} == {"900001"}
    assert {row["category"] for row in rows} == {"breast_imaging"}
    assert {row["age_bucket"] for row in rows} == {"40-49"}
    assert {row["sexo"] for row in rows} == {"Feminino"}


def test_potential_filters_by_observed_evidence_type(client):
    rows = client.get("/potential", params={"observed_evidence_type": "OBSERVED"}).json()
    assert len(rows) == TOTAL_ROWS
    assert {row["observed_evidence_type"] for row in rows} == {"OBSERVED"}


def test_potential_includes_sealed_holdout(client, session_factory):
    session = session_factory()
    try:
        period_id = session.execute(select(Potential.period_id)).scalars().first()
        session.add(
            Potential(
                period_id=period_id,
                cd_municipio="999999",
                sg_uf="AC",
                category="breast_imaging",
                age_bucket="40-49",
                sexo="Feminino",
                exposure=100,
                claim_count=1,
                observed_evidence_type="OBSERVED",
                predicted_evidence_type="MODEL_PREDICTED",
                prediction_origin="SEALED_HOLDOUT",
                split="sealed_holdout",
            )
        )
        session.commit()
    finally:
        session.close()

    response = client.get("/potential", params={"municipality": "999999"})
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["prediction_origin"] == "SEALED_HOLDOUT"
    assert response.headers["X-Total-Count"] == "1"


def test_rankings_city(client):
    rows = client.get("/rankings", params={"level": "city", "top_n": 5}).json()
    assert len(rows) <= 5
    assert [row["rank"] for row in rows] == list(range(1, len(rows) + 1))
    assert all(row["cd_municipio"] for row in rows)
    assert all("expected_events" in row for row in rows)
    assert all(row["measure"] == "service_event_equivalents" for row in rows)


def test_rankings_orders_by_expected_events(client):
    rows = client.get("/rankings", params={"level": "city", "top_n": 5}).json()
    events = [row["expected_events"] for row in rows]
    assert events == sorted(events, reverse=True)


def test_rankings_state(client):
    rows = client.get("/rankings", params={"level": "state"}).json()
    assert {row["sg_uf"] for row in rows} == set(domain.NORTH_STATES)
    assert all(row["cd_municipio"] is None for row in rows)
    assert all(row["nm_municipio"] is None for row in rows)


def test_rankings_uses_current_period_only(client):
    response = _upload(client, _csv_bytes([_csv_row("202508", municipio="955555", claim=0)]))
    assert response.status_code == 201, response.text
    rows = client.get("/rankings", params={"level": "city"}).json()
    assert {row["cd_municipio"] for row in rows} == {"955555"}


def test_rankings_service_filter(client):
    rows = client.get("/rankings", params={"level": "city", "service": "breast_imaging"}).json()
    assert rows
    assert {row["service"] for row in rows} == {"breast_imaging"}
    assert {row["measure"] for row in rows} == {"service_expected_events"}


def test_rankings_counts_exposure_once_across_services(client):
    cross = {
        row["cd_municipio"]: row["exposure"]
        for row in client.get("/rankings", params={"level": "city"}).json()
    }
    single = {
        row["cd_municipio"]: row["exposure"]
        for row in client.get(
            "/rankings", params={"level": "city", "service": "breast_imaging"}
        ).json()
    }
    assert cross == single


def test_rankings_pareto_subset(client):
    everything = client.get("/rankings", params={"level": "city"}).json()
    frontier = client.get("/rankings", params={"level": "city", "pareto": "true"}).json()
    assert 0 < len(frontier) <= len(everything)
    assert all(row["pareto"] for row in frontier)


def test_rankings_rejects_bad_level(client):
    assert client.get("/rankings", params={"level": "galaxy"}).status_code == 400


# The fixture gives 900001-900004 ample support in every stratum, alternates thin and ample
# for 900005 onward, and leaves 906001/906002 with no mix at all.
AMPLE_MUNICIPALITY = "900001"
THIN_MUNICIPALITY = "902001"
NO_MIX_MUNICIPALITY = "906002"


def test_gate_falls_back_to_bundled_snapshot(monkeypatch, tmp_path):
    monkeypatch.setattr(art7, "results_dir", lambda: tmp_path)
    status = gates.evaluate_release_gate()
    assert status.status == "PASS"
    assert status.reason


def test_release_gate_blocks_when_evidence_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(art7, "results_dir", lambda: tmp_path)
    monkeypatch.setattr(art7, "BUNDLED_GATE_SNAPSHOT", tmp_path / "missing.json")
    status = gates.evaluate_release_gate()
    assert status.status == "BLOCK"
    assert status.open is False


def test_plans_blocks_when_release_evidence_missing(client, monkeypatch, tmp_path):
    """A closed release gate refuses the layer, inside the envelope rather than as a 409."""
    monkeypatch.setattr(art7, "results_dir", lambda: tmp_path)
    monkeypatch.setattr(art7, "BUNDLED_GATE_SNAPSHOT", tmp_path / "missing.json")
    response = client.get("/plans")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["gate"]["status"] == "BLOCK"
    assert body["gate"]["reason"]
    assert body["rows"] == []


def test_plans_serves_post_stratified_rows(client):
    response = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY})
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["rows"]
    row = body["rows"][0]
    assert row["cd_municipio"] == AMPLE_MUNICIPALITY
    assert row["cd_operadora"] and row["cd_plano"]
    assert row["category"] and row["sexo"] and row["age_bucket"]
    assert row["predicted_evidence_type"] == "POST_STRATIFIED"


def test_plans_gate_passes_on_ample_support(client):
    body = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY}).json()
    assert body["gate"]["status"] == "PASS"
    assert all(row["support_level"] == "ADEQUATE" for row in body["rows"])


def test_plans_gate_warns_on_thin_support(client):
    body = client.get("/plans", params={"municipality": THIN_MUNICIPALITY, "limit": 5000}).json()
    assert body["gate"]["status"] == "WARN"
    assert "census members" in body["gate"]["reason"]
    assert any(row["support_level"] == "THIN" for row in body["rows"])


def test_plans_gate_is_graded_per_slice(client):
    """The same period grades differently once the slice narrows to a covered municipality."""
    whole = client.get("/plans", params={"limit": 1}).json()
    ample = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY}).json()
    assert whole["available"] is True
    assert ample["gate"]["status"] == "PASS"
    assert whole["gate"]["status"] in {"WARN", "PASS"}


def test_plans_blocks_when_slice_has_no_mix(client):
    body = client.get("/plans", params={"municipality": NO_MIX_MUNICIPALITY}).json()
    assert body["available"] is False
    assert body["gate"]["status"] == "BLOCK"
    assert "no plan mix" in body["gate"]["reason"] or "no census stratum" in body["gate"]["reason"]


def test_plans_shares_sum_to_one_per_stratum(client, session_factory):
    """A stratum's plans must add back to the modelled cell, not invent or lose exposure.

    This is the post-stratification invariant: splitting a cell across plans is a partition, so
    the parts sum to the whole and the row count matches the plans present in the mix.
    """
    rows = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()["rows"]
    cells = _group(rows, ("category", "sexo", "age_bucket"))
    assert cells
    session = session_factory()
    try:
        for cell in cells.values():
            modelled = session.execute(
                select(Potential.exposure).where(
                    Potential.cd_municipio == AMPLE_MUNICIPALITY,
                    Potential.category == cell[0]["category"],
                    Potential.sexo == cell[0]["sexo"],
                    Potential.age_bucket == cell[0]["age_bucket"],
                )
            ).scalar_one()
            assert abs(sum(r["exposure"] for r in cell) - modelled) < 0.01
    finally:
        session.close()


def test_plans_expected_events_split_like_exposure(client, session_factory):
    """Expected events partition the same way exposure does, since both scale by the share."""
    rows = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()["rows"]
    cells = _group(rows, ("category", "sexo", "age_bucket"))
    assert cells
    session = session_factory()
    try:
        for cell in cells.values():
            modelled = session.execute(
                select(Potential.predicted_expected_events).where(
                    Potential.cd_municipio == AMPLE_MUNICIPALITY,
                    Potential.category == cell[0]["category"],
                    Potential.sexo == cell[0]["sexo"],
                    Potential.age_bucket == cell[0]["age_bucket"],
                )
            ).scalar_one()
            served = sum(r["predicted_expected_events"] for r in cell)
            assert abs(served - modelled) < 1e-3
    finally:
        session.close()


def test_plans_filters_by_operator_and_plan(client):
    body = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()
    operator = body["rows"][0]["cd_operadora"]
    plan = body["rows"][0]["cd_plano"]
    filtered = client.get(
        "/plans",
        params={"municipality": AMPLE_MUNICIPALITY, "cd_operadora": operator, "limit": 5000},
    ).json()
    assert filtered["rows"]
    assert {row["cd_operadora"] for row in filtered["rows"]} == {operator}
    by_plan = client.get(
        "/plans",
        params={"municipality": AMPLE_MUNICIPALITY, "cd_plano": plan, "limit": 5000},
    ).json()
    assert {row["cd_plano"] for row in by_plan["rows"]} == {plan}


def test_plans_operator_and_plan_filters_compose(client):
    body = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()
    operator = body["rows"][0]["cd_operadora"]
    plan = body["rows"][0]["cd_plano"]
    both = client.get(
        "/plans",
        params={
            "municipality": AMPLE_MUNICIPALITY,
            "cd_operadora": operator,
            "cd_plano": plan,
            "limit": 5000,
        },
    ).json()
    assert both["rows"]
    assert {row["cd_operadora"] for row in both["rows"]} == {operator}
    assert {row["cd_plano"] for row in both["rows"]} == {plan}


def test_plans_rejects_unknown_operator_or_plan(client):
    for params in ({"cd_operadora": "NOPE"}, {"cd_plano": "NOPE"}):
        response = client.get("/plans", params=params)
        assert response.status_code == 422
        assert "NOPE" in response.text


def test_plans_rejects_too_many_filter_values(client):
    values = [f"v{i}" for i in range(domain.MAX_PLANS_FILTER_VALUES + 1)]
    response = client.get("/plans", params=[("cd_operadora", v) for v in values])
    assert response.status_code == 422


def test_plans_paginates(client):
    first = client.get("/plans", params={"limit": 5, "offset": 0}).json()
    second = client.get("/plans", params={"limit": 5, "offset": 5}).json()
    assert len(first["rows"]) == 5
    assert first["total"] > 5
    assert first["offset"] == 0 and second["offset"] == 5
    assert [r["cd_plano"] for r in first["rows"]] != [r["cd_plano"] for r in second["rows"]]


def test_plans_total_matches_unpaged_filtered_count(client):
    body = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 1}).json()
    full = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()
    assert body["total"] == full["total"]
    assert len(full["rows"]) == body["total"]


def test_plans_returns_basket_totals(client):
    """The basket total counts exposure once and expected events over the counted services."""
    body = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()
    rows = body["rows"]
    assert len(rows) == body["total"]
    assert {r["category"] for r in rows} == set(domain.SERVICES)
    # expected events sum over every served row: services x plans.
    assert body["totals"]["predicted_expected_events"] == pytest.approx(
        sum(r["predicted_expected_events"] for r in rows), abs=1e-3
    )
    # exposure is counted once per profile, so it does not grow with the five services.
    per_service = client.get(
        "/plans",
        params={"municipality": AMPLE_MUNICIPALITY, "service": "breast_imaging", "limit": 5000},
    ).json()["totals"]["exposure"]
    assert body["totals"]["exposure"] == pytest.approx(per_service, abs=1e-6)


def test_plans_filters_endpoint_lists_operators_and_plans(client):
    filters = client.get("/plans/filters").json()
    assert filters["operators"] and filters["plans"]
    row = client.get("/plans", params={"limit": 1}).json()["rows"][0]
    assert row["cd_operadora"] in filters["operators"]
    assert row["cd_plano"] in filters["plans"]


def test_plans_gate_passes_when_thin_exposure_is_immaterial():
    status = gates.evaluate_plans_gate(
        strata=100,
        thin_strata=70,
        thin_exposure=1.0,
        served_exposure=100.0,
        period_code="202507",
        mix_loaded=True,
        release=gates.GateStatus("PASS", "test"),
    )
    assert status.status == "PASS"
    assert "1.0%" in status.reason


def test_plans_gate_warns_when_thin_exposure_is_material():
    status = gates.evaluate_plans_gate(
        strata=100,
        thin_strata=70,
        thin_exposure=50.0,
        served_exposure=100.0,
        period_code="202507",
        mix_loaded=True,
        release=gates.GateStatus("PASS", "test"),
    )
    assert status.status == "WARN"
    assert "50.0%" in status.reason


def test_plans_orders_deterministically(client):
    rows = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()["rows"]
    keys = [
        (r["cd_municipio"], r["category"], r["age_bucket"], r["sexo"], r["cd_operadora"], r["cd_plano"])
        for r in rows
    ]
    assert keys == sorted(keys)


def test_plans_filters_by_profile(client):
    rows = client.get(
        "/plans",
        params={
            "municipality": AMPLE_MUNICIPALITY,
            "service": "breast_imaging",
            "age": "40-49",
            "sex": "Feminino",
            "limit": 5000,
        },
    ).json()["rows"]
    assert rows
    assert {row["category"] for row in rows} == {"breast_imaging"}
    assert {row["age_bucket"] for row in rows} == {"40-49"}
    assert {row["sexo"] for row in rows} == {"Feminino"}


def test_plans_rejects_bad_limit(client):
    assert client.get("/plans", params={"limit": 0}).status_code == 422
    assert client.get("/plans", params={"limit": domain.MAX_PLANS_LIMIT + 1}).status_code == 422
    assert client.get("/plans", params={"offset": -1}).status_code == 422


def test_plans_no_service_names_every_service_as_counted(client):
    """AC: with no service the response is the all-services total and says so.

    Without ``counted_services`` a client cannot label the figure, and "total" is ambiguous
    between one service and all five.
    """
    body = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}).json()
    assert body["counted_services"] == list(domain.SERVICES)
    assert {row["category"] for row in body["rows"]} == set(domain.SERVICES)


def test_plans_subset_names_exactly_the_counted_services(client):
    """AC: a subset selection is the sum over that subset, and the response names it."""
    subset = ["biopsy_diagnostic", "radiotherapy"]
    body = client.get(
        "/plans",
        params={
            "municipality": AMPLE_MUNICIPALITY,
            "service": subset,
            "limit": 5000,
        },
    ).json()
    assert body["counted_services"] == subset
    assert {row["category"] for row in body["rows"]} == set(subset)


def test_plans_single_service_matches_its_own_row(client):
    """AC: a single-service request equals that service's own row.

    The single-service selection is the degenerate subset, so its rows must be exactly the
    all-services response restricted to that category.
    """
    all_services = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()["rows"]
    one = client.get(
        "/plans",
        params={"municipality": AMPLE_MUNICIPALITY, "service": "biopsy_diagnostic", "limit": 5000},
    ).json()["rows"]

    expected = [
        (r["cd_operadora"], r["cd_plano"], r["sexo"], r["age_bucket"])
        for r in all_services
        if r["category"] == "biopsy_diagnostic"
    ]
    got = [(r["cd_operadora"], r["cd_plano"], r["sexo"], r["age_bucket"]) for r in one]
    assert sorted(got) == sorted(expected)


def test_plans_exposure_counted_once_not_summed_over_services(client):
    """AC: exposure in a basket response equals the exposure of any single service.

    V2 repeats the same cell exposure across the five service rows, so summing exposure over a
    basket inflates it fivefold. Each row carries the cell's share for its plan, and the five
    service rows of one profile must report the same exposure, not five times it.
    """
    rows = client.get(
        "/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()["rows"]
    profiles = {}
    for row in rows:
        profiles.setdefault((row["cd_operadora"], row["cd_plano"], row["sexo"], row["age_bucket"]), {})[
            row["category"]
        ] = row["exposure"]

    assert profiles, "fixture must produce post-stratified rows"
    for profile, per_category in profiles.items():
        values = set(per_category.values())
        # Every service in the basket reports the same exposure for this profile: counted once.
        assert len(values) == 1, f"exposure differs across services for {profile}: {per_category}"


def test_plans_scope_fields_distinguish_aggregate_from_selected(client):
    """AC: the response says whether operator and plan are a selection or an aggregate."""
    rows = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5}).json()
    assert rows["operator_scope"] == "AGGREGATE"
    assert rows["plan_scope"] == "AGGREGATE"

    selected = client.get(
        "/plans",
        params={"municipality": AMPLE_MUNICIPALITY, "cd_operadora": "OP001", "limit": 5},
    ).json()
    assert selected["operator_scope"] == "SELECTED"
    assert selected["plan_scope"] == "AGGREGATE"
    assert {r["cd_operadora"] for r in selected["rows"]} == {"OP001"}


def test_plans_reports_uncovered_strata_effect(client):
    """DoD: the uncovered-strata rule is implemented and its effect is reported.

    The rule is DROP, so a stratum the census does not cover is left out of the expansion. The
    response states the rule and how many strata and cells it removed, so a partial month is
    visible rather than silently short.
    """
    body = client.get("/plans", params={"period": "202507", "limit": 1}).json()
    coverage = body["coverage"]
    assert coverage["rule"] == "DROP"
    assert coverage["modelled_strata"] > 0
    # The synthetic fixture declares two municipalities with no census mix at all, so the
    # whole-period slice legitimately drops their strata. The point of the assertion is that
    # the rule is visible, not that the number is zero.
    assert coverage["uncovered_strata"] == 24
    assert coverage["dropped_rows"] == 24 * len(domain.SERVICES)


def test_plans_coverage_counts_a_stratum_the_census_misses(client, session_factory):
    """A stratum with no census rows is dropped, and the response says it was."""
    session = session_factory()
    try:
        # A modelled cell in a stratum the mix does not cover: no PlanMix rows carry its key.
        session.add(
            Potential(
                period_id=session.execute(
                    select(Period.id).where(Period.period_code == "202507")
                ).scalar_one(),
                cd_municipio=THIN_MUNICIPALITY,
                sg_uf="AC",
                category=domain.SERVICES[0],
                age_bucket="80+",
                sexo="Feminino",
                exposure=500,
                claim_count=1,
            )
        )
        session.commit()
    finally:
        session.close()

    body = client.get(
        "/plans", params={"municipality": THIN_MUNICIPALITY, "age_bucket": "80+", "limit": 5000}
    ).json()
    coverage = body["coverage"]
    assert coverage["uncovered_strata"] == 1
    assert coverage["dropped_rows"] == 1
    # The modelled cell produced no row: the rule dropped it.
    assert all(row["age_bucket"] != "80+" for row in body["rows"])


def test_plans_rows_carry_evidence_and_model_version(client):
    """AC: every returned value carries POST_STRATIFIED and a model_version."""
    body = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 20}).json()
    assert body["rows"]
    for row in body["rows"]:
        assert row["predicted_evidence_type"] == "POST_STRATIFIED"
        assert row["model_version"], f"row missing model_version: {row}"


def test_plans_gate_counts_thin_strata_as_a_number(client, session_factory):
    """The reported thin count must be an integer count, not a collapsed boolean.

    `thin` is a boolean expression, so a `sum()` over it without a cast inherits the boolean
    type and returns 1 for "at least one". That turned 2,787 thin strata into "1 of 3,976"
    and made every real period look almost entirely well supported.
    """
    session = session_factory()
    try:
        support, _, thin = planstrat.support_columns()
        expected = session.execute(
            select(func.count()).select_from(support).where(thin)
        ).scalar_one()
        _strata, thin_strata, _served, _thin_exposure = session.execute(
            planstrat.support_summary_query(planstrat.mix_period_id("202507"))
        ).one()
    finally:
        session.close()

    assert expected > 1, "fixture must contain more than one thin stratum to be a regression"
    assert thin_strata == expected

    reason = client.get("/plans", params={"limit": 1}).json()["gate"]["reason"]
    reported = int(reason.split(" of ")[0].removeprefix("1 of ").split()[0])
    assert reported == expected


def test_plans_unfiltered_is_pinned_to_one_period(client, session_factory):
    """Without a period filter the join must not reach across every loaded month.

    A second period carries its own cells and mix, so a cross-period total would be roughly
    double the pinned one and the gate would describe a period nobody asked about.
    """
    session = session_factory()
    try:
        period = Period(
            period_code="202412",
            label="December 2024 (synthetic)",
            reference_month=date(2024, 12, 1),
            source="synthetic",
            is_current=False,
        )
        session.add(period)
        session.flush()
        for category in domain.SERVICES:
            session.add(
                Potential(
                    period_id=period.id,
                    cd_municipio=AMPLE_MUNICIPALITY,
                    sg_uf="AC",
                    category=category,
                    age_bucket="40-49",
                    sexo="Feminino",
                    exposure=1000,
                    claim_count=5,
                    predicted_expected_events=2.0,
                )
            )
        session.add(
            PlanMix(
                period_id=period.id,
                cd_municipio=AMPLE_MUNICIPALITY,
                sg_uf="AC",
                sexo="Feminino",
                age_bucket="40-49",
                cd_operadora="OP001",
                cd_plano="PL0001",
                modalidade="Ambulatorial",
                beneficiarios=400,
                share=1.0,
            )
        )
        session.commit()
    finally:
        session.close()

    # 202507 is still the latest period holding a mix, so it stays the default.
    pinned = client.get("/plans", params={"municipality": AMPLE_MUNICIPALITY, "limit": 5000}).json()
    assert {row["period_code"] for row in pinned["rows"]} == {"202507"}
    assert pinned["total"] == len(client.get(
        "/plans", params={"period": "202507", "municipality": AMPLE_MUNICIPALITY, "limit": 5000}
    ).json()["rows"])

    explicit = client.get("/plans", params={"period": "202412", "limit": 5000}).json()
    assert {row["period_code"] for row in explicit["rows"]} == {"202412"}
    assert explicit["total"] == len(domain.SERVICES)


def test_meta_gate_matches_plans_gate(client):
    meta_gate = client.get("/meta").json()["gates"]["plans"]
    plans_gate = client.get("/plans", params={"limit": 1}).json()["gate"]
    assert meta_gate["status"] == plans_gate["status"]


def _group(rows, keys):
    """Group rows by the given fields, preserving order."""
    grouped = {}
    for row in rows:
        grouped.setdefault(tuple(row[k] for k in keys), []).append(row)
    return grouped


def test_segments(client):
    rows = client.get("/segments").json()
    assert len(rows) == len(domain.NORTH_STATES) * 2
    assert {row["cluster_label"] for row in rows}


def test_model_cards(client):
    rows = client.get("/model").json()
    assert len(rows) == 6
    recommended = [row for row in rows if row["recommended"]]
    assert [row["model_id"] for row in recommended] == ["stratified_rate_benchmark"]
    assert all(row["selection_metric"] == "exposure_weighted_mae" for row in rows)


def test_model_card_seeded_with_real_metrics():
    cards = {card["model_id"]: card for card in load_model_cards()}
    benchmark = cards["stratified_rate_benchmark"]
    assert benchmark["cv_test_mae"] == pytest.approx(1.1023167089651962)
    assert benchmark["sealed_exposure_weighted_mae"] == pytest.approx(0.8088055162370585)


def test_bundled_model_cards_match_live():
    assert load_model_cards() == load_model_cards_bundled()


def test_production_settings_require_database_and_key():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="sqlite:///dashboard_local.db",
            dashboard_api_key="k",
        )
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="postgresql://user:pass@host/db",
            dashboard_api_key="",
        )
    # Production must not keep the development session secret, or a session cookie could be forged.
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="postgresql://user:pass@host/db",
            dashboard_api_key="k",
        )
    settings = Settings(
        environment="production",
        database_url="postgresql://user:pass@host/db",
        dashboard_api_key="k",
        auth_session_secret="a-real-production-session-secret",
    )
    assert settings.is_production is True
    assert settings.auth_cookie_secure is True


def _csv_row(reference_month="202508", municipio="900001", sg_uf="AC",
             category="breast_imaging", age="40-49", sexo="Feminino", exposure=120, claim=3):
    rate = (claim / exposure * 1000) if exposure else 0.0
    return {
        "CD_MUNICIPIO_BENEFICIARIO": municipio, "SG_UF_BENEFICIARIO": sg_uf,
        "category": category, "age_bucket": age, "SEXO": sexo,
        "QT_BENEFICIARIO_ATIVO": exposure, "claim_count": claim,
        "rate_per_1000": rate, "reference_month": reference_month,
    }


CSV_COLUMNS = [
    "CD_MUNICIPIO_BENEFICIARIO", "SG_UF_BENEFICIARIO", "category", "age_bucket",
    "SEXO", "QT_BENEFICIARIO_ATIVO", "claim_count", "rate_per_1000", "reference_month",
]


def _csv_bytes(rows, columns=None):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns or CSV_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue().encode()


def _upload(client, data, **form):
    files = {"file": ("month.csv", data, "text/csv")}
    return client.post("/datasets", headers={"X-API-Key": "test-key"}, files=files,
                       data=form or {"source": "ans"})


def test_dataset_post_requires_api_key_or_an_admin_session(anon_client):
    # No session and no key, or a wrong key: refused. The admin session (the `client` fixture) and
    # the shared key are the two ways in.
    data = _csv_bytes([_csv_row()])
    files = {"file": ("month.csv", data, "text/csv")}
    assert anon_client.post("/datasets", files=files).status_code == 401
    assert anon_client.post("/datasets", headers={"X-API-Key": "wrong"}, files=files).status_code == 401


def test_dataset_upload_creates_period_and_makes_it_current(client):
    response = _upload(client, _csv_bytes([_csv_row("202508")]))
    assert response.status_code == 201, response.text
    assert response.json() == {"period_code": "202508", "rows_ingested": 1}
    periods = {p["period_code"]: p for p in client.get("/meta").json()["periods"]}
    assert periods["202508"]["is_current"] is True
    assert periods["202507"]["is_current"] is False


def test_dataset_upload_duplicate_period_conflicts(client):
    assert _upload(client, _csv_bytes([_csv_row("202507")])).status_code == 409


def test_dataset_upload_rejects_duplicate_keys(client):
    row = _csv_row("202512")
    assert _upload(client, _csv_bytes([row, dict(row)])).status_code == 422


def test_dataset_upload_rejects_multiple_months(client):
    rows = [_csv_row("202508"), _csv_row("202509", municipio="900002")]
    assert _upload(client, _csv_bytes(rows)).status_code == 422


def test_dataset_upload_rejects_negative_exposure(client):
    assert _upload(client, _csv_bytes([_csv_row("202508", exposure=-5)])).status_code == 422


def test_dataset_upload_rejects_unknown_domain(client):
    for overrides in ({"category": "nope"}, {"age": "banana"}, {"sexo": "Outro"}, {"sg_uf": "SP"}):
        assert _upload(client, _csv_bytes([_csv_row("202508", **overrides)])).status_code == 422


def test_dataset_upload_rejects_missing_column(client):
    row = _csv_row("202508")
    row.pop("claim_count")
    columns = [c for c in CSV_COLUMNS if c != "claim_count"]
    response = _upload(client, _csv_bytes([row], columns=columns))
    assert response.status_code == 422
    assert "claim_count" in response.text


def test_dataset_upload_rejects_partner_columns(client):
    row = _csv_row("202509")
    row["MARKET_SHARE_PCT"] = 42.0
    response = _upload(client, _csv_bytes([row], columns=CSV_COLUMNS + ["MARKET_SHARE_PCT"]))
    assert response.status_code == 422
    assert "MARKET_SHARE_PCT" in response.text


def test_dataset_upload_rejects_sealed_rows(client):
    row = _csv_row("202511")
    row["split"] = "sealed_holdout"
    response = _upload(client, _csv_bytes([row], columns=CSV_COLUMNS + ["split"]))
    assert response.status_code == 422


def test_dataset_upload_keeps_newer_month_current(client):
    assert _upload(client, _csv_bytes([_csv_row("202508")])).status_code == 201
    assert _upload(client, _csv_bytes([_csv_row("202506", municipio="900002")])).status_code == 201
    periods = {p["period_code"]: p for p in client.get("/meta").json()["periods"]}
    assert periods["202508"]["is_current"] is True
    assert periods["202506"]["is_current"] is False


def test_confidentiality_guard():
    with pytest.raises(PartnerConfidentialError):
        assert_public_columns(["cd_municipio", "MARKET_SHARE_PCT"])
    with pytest.raises(PartnerConfidentialError):
        assert_public_path("data/raw/partner/extracted/market_share.csv")
    assert_public_columns(["cd_municipio", "sg_uf"])
    assert_public_path("data/interim/modeling_dataset_v2_202507.csv")


def test_fixture_is_marked_synthetic():
    fixture = load_fixture()
    assert fixture["synthetic"] is True


def test_potential_reflects_loaded_rows(client, session_factory):
    from pathlib import Path

    from load_neon import load_into

    rows = [
        {
            "cd_municipio": "700001",
            "sg_uf": "RO",
            "nm_municipio": "Cidade X",
            "category": "breast_imaging",
            "age_bucket": "40-49",
            "sexo": "Feminino",
            "exposure": 123,
            "claim_count": 4,
            "observed_rate_per_1000": 32.5,
            "predicted_rate_per_1000": 30.0,
            "predicted_expected_events": 3.69,
            "observed_evidence_type": "OBSERVED",
            "predicted_evidence_type": "MODEL_PREDICTED",
            "prediction_origin": "OOF_DEVELOPMENT",
            "model_version": "202507",
            "split": "development",
        }
    ]
    session = session_factory()
    try:
        load_into(session, rows)
    finally:
        session.close()

    got = client.get("/potential", params={"uf": "RO"}).json()
    assert len(got) == 1
    assert got[0]["cd_municipio"] == "700001"
    assert got[0]["claim_count"] == 4


def test_rankings_reflects_loaded_rows(client, session_factory):
    """The same rows the loader writes are what /rankings serves, ranked by expected events."""
    from load_neon import load_into

    def loaded_row(municipality, exposure, predicted_rate):
        return {
            "cd_municipio": municipality,
            "sg_uf": "RO",
            "nm_municipio": f"Cidade {municipality}",
            "category": "breast_imaging",
            "age_bucket": "40-49",
            "sexo": "Feminino",
            "exposure": exposure,
            "claim_count": 3,
            "observed_rate_per_1000": 3.0,
            "predicted_rate_per_1000": predicted_rate,
            "predicted_expected_events": predicted_rate / 1000 * exposure,
            "observed_evidence_type": "OBSERVED",
            "predicted_evidence_type": "MODEL_PREDICTED",
            "prediction_origin": "OOF_DEVELOPMENT",
            "model_version": "202507",
            "training_support_n": 10,
            "training_support_exposure": float(exposure),
            "fallback_level": "stratum",
            "out_of_support_flag": False,
            "split": "development",
        }

    rows = [
        loaded_row("700001", exposure=1000, predicted_rate=5.0),
        loaded_row("700002", exposure=2000, predicted_rate=9.0),
    ]
    session = session_factory()
    try:
        load_into(session, rows, period_code="202508", reference_month=date(2025, 8, 1))
    finally:
        session.close()

    rankings = client.get("/rankings", params={"level": "city"}).json()
    assert {row["cd_municipio"] for row in rankings} == {"700001", "700002"}
    assert [row["cd_municipio"] for row in rankings] == ["700002", "700001"]
    assert all(row["measure"] == "service_event_equivalents" for row in rankings)
    assert rankings[0]["expected_events"] > rankings[1]["expected_events"]


def test_request_path_does_not_import_heavy_libraries():
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[1] / "app"
    prefixes = ("import pandas", "from pandas", "import sklearn", "from sklearn",
                "import numpy", "from numpy")
    offenders = []
    for path in app_dir.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(prefixes):
                offenders.append(str(path.relative_to(app_dir)))
                break
    assert offenders == []

"""``GET /plans``: the post-stratified treatment basket.

A modelled cell is a (municipality, service, age bucket, sex) profile. The public beneficiary
census splits the people in such a profile across operators and plans. This endpoint joins the
two on the profile and multiplies the modelled counts by each plan's census share, so a reader
can ask which plans sit behind a municipality's potential without any plan-level behaviour
being claimed: the rate belongs to the profile, only the counts are split.

The join itself lives in :mod:`app.planstrat`. The gate is graded per request over the slice
actually being served rather than once per period, so narrowing to a well-covered municipality
can turn a ``WARN`` into a ``PASS``. See :mod:`app.gates`.
"""

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Float, and_, func, select

from .. import domain, planstrat
from ..deps import DbSession
from ..gates import BLOCKED, evaluate_plans_gate
from ..models import Period, PlanMix, Potential
from ..schemas import CoverageOut, PlanCityOut, PlanFiltersOut, PlansOut, PlansTotalsOut

router = APIRouter(tags=["plans"])


def _cell_conditions(
    period_code: str | None,
    uf: str | None,
    municipality: list[str] | None,
    service: list[str] | None,
    age: str | None,
    sex: str | None,
) -> list:
    """Filters that select modelled cells.

    ``period_code`` is the resolved period, not the raw query param, so an unfiltered request
    is still pinned to one period. Leaving it open would let the profile join reach across every
    loaded month and report a total and a gate for a period the caller never asked about.
    """
    conditions = []
    if period_code is not None:
        conditions.append(Period.period_code == period_code)
    if uf is not None:
        conditions.append(Potential.sg_uf == uf)
    if municipality:
        conditions.append(Potential.cd_municipio.in_(municipality))
    if service:
        conditions.append(Potential.category.in_(service))
    if age is not None:
        conditions.append(Potential.age_bucket == age)
    if sex is not None:
        conditions.append(Potential.sexo == sex)
    return conditions


def _mix_conditions(cd_operadora: list[str] | None, cd_plano: list[str] | None) -> list:
    """Filters that select plans inside a stratum."""
    conditions = []
    if cd_operadora:
        conditions.append(PlanMix.cd_operadora.in_(cd_operadora))
    if cd_plano:
        conditions.append(PlanMix.cd_plano.in_(cd_plano))
    return conditions


def _basket_totals(db: DbSession, cell_conditions: list, mix_conditions: list) -> tuple[float, float]:
    """The slice's exposure (once per profile) and expected events (per counted service).

    One modelled cell is repeated across services with the same exposure, so summing the plan
    rows would multiply exposure by the number of counted services. The rows are collapsed to
    one per (profile, plan) first, which keeps ``cell_exposure * share`` counted once per
    profile, while ``predicted_expected_events * share`` stays summed over the services the
    caller asked for. With every service and no operator/plan filter the shares in a profile
    sum to 1, so ``exposure`` equals any single service's exposure.
    """
    per_plan = (
        select(
            Potential.period_id.label("period_id"),
            Potential.cd_municipio.label("cd_municipio"),
            Potential.sexo.label("sexo"),
            Potential.age_bucket.label("age_bucket"),
            func.max(Potential.exposure).label("cell_exposure"),
            PlanMix.share.label("share"),
            func.sum(Potential.predicted_expected_events * PlanMix.share).label("expected_events"),
        )
        .select_from(Potential)
        .join(PlanMix, planstrat.profile_join())
        .join(Period, Potential.period_id == Period.id)
        .where(*cell_conditions, *mix_conditions)
        .group_by(
            Potential.period_id,
            Potential.cd_municipio,
            Potential.sexo,
            Potential.age_bucket,
            PlanMix.cd_operadora,
            PlanMix.cd_plano,
            PlanMix.share,
        )
        .subquery()
    )
    exposure, expected = db.execute(
        select(
            func.coalesce(func.sum(per_plan.c.cell_exposure * per_plan.c.share), 0.0),
            func.coalesce(func.sum(per_plan.c.expected_events), 0.0),
        ).select_from(per_plan)
    ).one()
    return float(exposure), float(expected)


def _resolve_period(db: DbSession, period: str | None) -> tuple[bool, str | None]:
    """Whether a plan mix is loaded, and for which period.

    Resolved from the mix alone, before the profile join, because a period with no mix cannot
    produce plan rows however many modelled cells it has. This is what turns a period that was
    never loaded with census data into ``BLOCK`` rather than a silently empty basket.
    """
    statement = select(Period.period_code).join(PlanMix, PlanMix.period_id == Period.id)
    if period is not None:
        statement = statement.where(Period.period_code == period)
    else:
        statement = statement.order_by(Period.period_code.desc()).limit(1)
    codes = list(db.execute(statement).scalars())
    if not codes:
        return False, period
    return True, codes[0]


def _reject_unknown(
    db: DbSession,
    period: str | None,
    cd_operadora: list[str] | None,
    cd_plano: list[str] | None,
) -> None:
    """Fail a filter naming an operator or plan the period does not have.

    ``422`` is used because the value is well formed but not part of this period's domain,
    which is the same distinction the CSV upload draws for an unknown category or age bucket.
    """
    checks = (
        ("cd_operadora", cd_operadora, PlanMix.cd_operadora),
        ("cd_plano", cd_plano, PlanMix.cd_plano),
    )
    for name, values, column in checks:
        if not values:
            continue
        conditions = [column.in_(values)]
        if period is not None:
            conditions.append(Period.period_code == period)
        known = set(
            db.execute(
                select(column)
                .select_from(PlanMix)
                .join(Period, PlanMix.period_id == Period.id)
                .where(*conditions)
                .distinct()
            ).scalars()
        )
        unknown = sorted(set(values) - known)
        if unknown:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"unknown {name} for this period: {', '.join(unknown)}",
            )


@router.get("/plans", response_model=PlansOut)
def list_plans(
    db: DbSession,
    period: str | None = Query(default=None),
    uf: str | None = Query(default=None),
    municipality: list[str] | None = Query(default=None),
    service: list[str] | None = Query(default=None),
    age: str | None = Query(default=None),
    sex: str | None = Query(default=None),
    cd_operadora: list[str] | None = Query(default=None),
    cd_plano: list[str] | None = Query(default=None),
    limit: int = Query(default=domain.DEFAULT_PLANS_LIMIT, ge=1, le=domain.MAX_PLANS_LIMIT),
    offset: int = Query(default=0, ge=0),
) -> PlansOut:
    for name, values in (
        ("municipality", municipality),
        ("service", service),
        ("cd_operadora", cd_operadora),
        ("cd_plano", cd_plano),
    ):
        if values and len(values) > domain.MAX_PLANS_FILTER_VALUES:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"at most {domain.MAX_PLANS_FILTER_VALUES} {name} values are accepted",
            )

    mix_loaded, period_code = _resolve_period(db, period)

    # An operator or plan the period has never seen is a client error, not an empty result:
    # a typo would otherwise look like a plan that covers nobody. Checked against the resolved
    # period so the same identifier is accepted or rejected consistently with the rows.
    _reject_unknown(db, period_code, cd_operadora, cd_plano)

    cell_conditions = _cell_conditions(period_code, uf, municipality, service, age, sex)
    mix_conditions = _mix_conditions(cd_operadora, cd_plano)

    if mix_loaded:
        strata, thin_strata, served_exposure, thin_exposure = db.execute(
            planstrat.support_summary_query(
                planstrat.mix_period_id(period_code), cell_conditions, mix_conditions
            )
        ).one()
    else:
        strata = thin_strata = 0
        served_exposure = thin_exposure = 0.0

    gate = evaluate_plans_gate(
        strata=int(strata),
        thin_strata=int(thin_strata),
        thin_exposure=float(thin_exposure),
        served_exposure=float(served_exposure),
        period_code=period_code,
        mix_loaded=mix_loaded,
    )

    counted_services = list(service) if service else list(domain.SERVICES)
    operator_scope = "SELECTED" if cd_operadora else "AGGREGATE"
    plan_scope = "SELECTED" if cd_plano else "AGGREGATE"

    # Cell filters only: the coverage rule is about strata, not about which plans are shown.
    coverage_cell_conditions = [
        condition for condition in cell_conditions if condition is not None
    ]
    modelled_strata, uncovered_strata, dropped_rows = db.execute(
        planstrat.coverage_query(planstrat.mix_period_id(period_code), coverage_cell_conditions)
    ).one()

    if gate.status == BLOCKED:
        return PlansOut(
            available=False,
            gate=gate.as_dict(),
            counted_services=counted_services,
            operator_scope=operator_scope,
            plan_scope=plan_scope,
            coverage=CoverageOut(
                rule=planstrat.UNCOVERED_STRATUM_RULE,
                modelled_strata=int(modelled_strata),
                uncovered_strata=int(uncovered_strata),
                dropped_rows=int(dropped_rows),
            ),
            totals=PlansTotalsOut(exposure=0.0, predicted_expected_events=0.0),
            total=0,
            limit=limit,
            offset=offset,
            rows=[],
        )

    total = db.execute(
        select(func.count())
        .select_from(Potential)
        .join(PlanMix, planstrat.profile_join())
        .join(Period, Potential.period_id == Period.id)
        .where(*cell_conditions, *mix_conditions)
    ).scalar_one()

    exposure_total, expected_total = _basket_totals(db, cell_conditions, mix_conditions)

    support_table, support_n_column, _ = planstrat.support_columns()
    statement = (
        select(
            Period.period_code,
            Potential.cd_municipio,
            Potential.sg_uf,
            Potential.nm_municipio,
            Potential.model_version,
            PlanMix.cd_operadora,
            PlanMix.cd_plano,
            PlanMix.modalidade,
            Potential.category,
            Potential.sexo,
            Potential.age_bucket,
            (Potential.exposure * PlanMix.share).cast(Float).label("exposure"),
            (Potential.predicted_expected_events * PlanMix.share)
            .cast(Float)
            .label("predicted_expected_events"),
            support_n_column,
        )
        .join(PlanMix, planstrat.profile_join())
        .join(Period, Potential.period_id == Period.id)
        .join(
            support_table,
            and_(
                support_table.c.period_id == PlanMix.period_id,
                support_table.c.cd_municipio == PlanMix.cd_municipio,
                support_table.c.sexo == PlanMix.sexo,
                support_table.c.age_bucket == PlanMix.age_bucket,
            ),
        )
        .where(*cell_conditions, *mix_conditions)
        .order_by(
            Potential.cd_municipio,
            Potential.category,
            Potential.age_bucket,
            Potential.sexo,
            PlanMix.cd_operadora,
            PlanMix.cd_plano,
        )
        .limit(limit)
        .offset(offset)
    )

    rows = []
    for record in db.execute(statement).all():
        support_n = int(record.support_n or 0)
        rows.append(
            PlanCityOut(
                period_code=record.period_code,
                cd_municipio=record.cd_municipio,
                sg_uf=record.sg_uf,
                nm_municipio=record.nm_municipio,
                cd_operadora=record.cd_operadora,
                cd_plano=record.cd_plano,
                modalidade=record.modalidade,
                category=record.category,
                sexo=record.sexo,
                age_bucket=record.age_bucket,
                exposure=round(float(record.exposure), 6),
                predicted_expected_events=round(
                    float(record.predicted_expected_events or 0.0), 6
                ),
                predicted_evidence_type="POST_STRATIFIED",
                model_version=record.model_version,
                support_n=support_n,
                support_level=domain.support_level(support_n),
            )
        )

    return PlansOut(
        available=True,
        gate=gate.as_dict(),
        counted_services=counted_services,
        operator_scope=operator_scope,
        plan_scope=plan_scope,
        coverage=CoverageOut(
            rule=planstrat.UNCOVERED_STRATUM_RULE,
            modelled_strata=int(modelled_strata),
            uncovered_strata=int(uncovered_strata),
            dropped_rows=int(dropped_rows),
        ),
        totals=PlansTotalsOut(
            exposure=round(exposure_total, 6),
            predicted_expected_events=round(expected_total, 6),
        ),
        total=int(total),
        limit=limit,
        offset=offset,
        rows=rows,
    )


@router.get("/plans/filters", response_model=PlanFiltersOut)
def list_plan_filters(
    db: DbSession,
    period: str | None = Query(default=None),
) -> PlanFiltersOut:
    """The operators and plans present in a period's loaded mix.

    This is the filter vocabulary ``GET /plans`` validates ``cd_operadora``/``cd_plano``
    against, served separately so ``GET /meta`` does not carry thousands of plan codes.
    """
    mix_loaded, period_code = _resolve_period(db, period)
    if not mix_loaded:
        return PlanFiltersOut(operators=[], plans=[])
    condition = Period.period_code == period_code
    operators = sorted(
        db.execute(
            select(PlanMix.cd_operadora)
            .select_from(PlanMix)
            .join(Period, PlanMix.period_id == Period.id)
            .where(condition)
            .distinct()
        ).scalars()
    )
    plans = sorted(
        db.execute(
            select(PlanMix.cd_plano)
            .select_from(PlanMix)
            .join(Period, PlanMix.period_id == Period.id)
            .where(condition)
            .distinct()
        ).scalars()
    )
    return PlanFiltersOut(operators=operators, plans=plans)

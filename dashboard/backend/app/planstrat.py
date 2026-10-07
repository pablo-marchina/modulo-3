"""Profile-level joins between modelled cells and the public plan mix.

``Potential`` holds one row per (municipality, service, age bucket, sex) profile and
``PlanMix`` holds one row per (municipality, sex, age bucket, operator, plan). Joining the two
on the profile is what turns modelled cells into plan rows.

The mix is service independent by construction, which is why ``category`` is absent from the
join: that is what expands a period's modelled cells into the plan grain instead of needing a
separate table per service.

The public census is the same population the V2 table models: on 202507 the V2-to-census exposure
ratio is 1.0 in every stratum, so a plan's share of its stratum is exact and the profile exposure
is not restated by the split. What varies is how many census members back a stratum, so the
stratum's support travels with each row and drives the gate.

This expansion is the served-database equivalent of ``src/business/post_stratify_plan_potential.py``
(#206): both apply the same rule, a plan carries its profile's rate split in proportion to its
census members, and both make the profile's plan rows conserve the profile's exposure and expected
events. #206 runs on the census files and writes an artifact; this module runs on the loaded
``Potential`` and ``PlanMix`` rows. The only difference is how the profile rows are scored: the
served rows carry the #193 origins (out-of-fold development, dev-fit sealed), while #206 scores
the census cells with the single July development table. The split rule itself is identical, and a
data-free parity test (``tests/test_planstrat_parity.py``) checks the two agree on the same fixture
given the same scoring, so the rule cannot drift unnoticed.

Support is aggregated in its own subquery rather than as a correlated scalar. A correlated
subquery would be auto-correlated to the outer ``plan_mix`` once that table is in the query's
FROM, silently returning one plan's count instead of the stratum's.
"""

from __future__ import annotations

from sqlalchemy import Float, Integer, and_, case, cast, exists, func, select

from . import domain
from .models import Period, PlanMix, Potential

STRATUM_KEYS = ("cd_municipio", "sexo", "age_bucket")

# The census does not line up with the modelled strata one-to-one, so a coverage rule is
# required rather than optional. The rule is DROP: a stratum the census does not cover has no
# share to distribute, so it is left out of the expansion instead of being back-filled with a
# municipality-level or national share. A fabricated share would be indistinguishable from a
# measured one in the response, and the whole point of carrying `support_n` per row is that a
# reader can see how thin the evidence is. Dropping keeps every served row traceable to a
# census count.
#
# The alternative, BLOCK, was rejected because the real census covers every modelled stratum
# once `FAIXA_ETARIA` is mapped onto the V2 buckets, so a block would be a rule that never
# fires and would still need a fallback for a future month. The effect of the rule is
# observable, though: `uncovered_strata` reports how many modelled strata the drop removed, so
# a partial month is visible instead of silently shorter.
UNCOVERED_STRATUM_RULE = "DROP"


def profile_join():
    """The join condition that expands modelled cells into plan rows."""
    return and_(
        PlanMix.period_id == Potential.period_id,
        PlanMix.cd_municipio == Potential.cd_municipio,
        PlanMix.sexo == Potential.sexo,
        PlanMix.age_bucket == Potential.age_bucket,
    )


def stratum_support_table():
    """One row per (period, municipality, sex, age bucket) with its census support.

    A stratum's support is the whole profile's member count, never an individual plan's. That
    is what makes the figure meaningful: a plan with 4 members in a stratum of 600 is well
    supported, and the same 4 in a stratum of 5 is not.
    """
    return (
        select(
            PlanMix.period_id.label("period_id"),
            PlanMix.cd_municipio.label("cd_municipio"),
            PlanMix.sexo.label("sexo"),
            PlanMix.age_bucket.label("age_bucket"),
            func.sum(PlanMix.beneficiarios).label("support_n"),
        )
        .group_by(
            PlanMix.period_id,
            PlanMix.cd_municipio,
            PlanMix.sexo,
            PlanMix.age_bucket,
        )
        .subquery()
    )


def support_columns():
    """``support_n`` and ``thin``, ready to select from a joined support table.

    ``thin`` is cast to an integer here, not at every call site: ``support_summary_query`` rolls
    the strata up with ``max(thin)``, and Postgres has no ``max(boolean)``. SQLite tolerated the
    uncased boolean, which is why the served path only failed once it ran against Neon.
    """
    support = stratum_support_table()
    return (
        support,
        support.c.support_n.label("support_n"),
        cast(support.c.support_n < domain.MIN_CENSUS_SUPPORT, Integer).label("thin"),
    )


def mix_period_id(period_code: str | None):
    """A predicate restricting a query to one period, or every period when absent.

    Always a predicate on :class:`Period`, so callers must keep ``Period`` in the FROM even
    when a period code was given. Comparing ``PlanMix.period_id`` to a period code instead
    would be satisfied by any row and would silently scan the wrong period.
    """
    if period_code is None:
        return Period.id.is_not(None)
    return Period.period_code == period_code


def support_summary_query(period_condition, extra_cell_conditions=(), extra_mix_conditions=()):
    """Grade the census support behind one slice.

    Returns distinct strata, thin strata, total served exposure and the exposure sitting in
    thin strata. Strata come from the mix, so the figures describe what a reader would
    actually be shown, and only strata that have a mix can be served at all. Exposure is the
    modelled cell's V2 exposure, which the V2 table repeats across services, so ``max`` over
    the profile's rows is the cell's exposure.
    """
    support, support_n, thin = support_columns()

    # The slice is the same join the rows come from, reduced to one entry per profile. Driving
    # it from the join rather than from the mix alone is what makes a cell filter effective: a
    # municipality with no mix contributes no rows, so it is absent here and the slice is empty.
    stratum = (
        select(
            Potential.cd_municipio.label("cd_municipio"),
            Potential.sexo.label("sexo"),
            Potential.age_bucket.label("age_bucket"),
            func.max(support_n).label("support_n"),
            func.max(thin).label("thin"),
            func.max(Potential.exposure).label("exposure"),
        )
        .join(PlanMix, profile_join())
        .join(Period, Potential.period_id == Period.id)
        .join(
            support,
            and_(
                support.c.period_id == PlanMix.period_id,
                support.c.cd_municipio == PlanMix.cd_municipio,
                support.c.sexo == PlanMix.sexo,
                support.c.age_bucket == PlanMix.age_bucket,
            ),
        )
        .where(period_condition, *extra_cell_conditions, *extra_mix_conditions)
        .group_by(Potential.cd_municipio, Potential.sexo, Potential.age_bucket)
        .subquery()
    )
    return db_counts(stratum)


def coverage_query(period_condition, extra_cell_conditions=()):
    """How many modelled strata and rows the coverage rule dropped for a slice.

    Counts the strata the caller asked about against the strata the census actually covers, so
    the effect of ``UNCOVERED_STRATUM_RULE`` is reported rather than merely applied. Returns
    the modelled strata, the uncovered strata, the modelled cells in them and the rows the
    drop removed. The rows figure is the modelled cells lost: an uncovered stratum has no plans
    in the mix, so no post-stratified row could have been built from it even in principle.
    """
    modelled = (
        select(
            Potential.cd_municipio.label("cd_municipio"),
            Potential.sexo.label("sexo"),
            Potential.age_bucket.label("age_bucket"),
            func.count().label("cells"),
        )
        .join(Period, Potential.period_id == Period.id)
        .where(period_condition, *extra_cell_conditions)
        .group_by(Potential.cd_municipio, Potential.sexo, Potential.age_bucket)
        .subquery()
    )
    support = stratum_support_table()
    covered_subquery = (
        select(
            support.c.cd_municipio.label("cd_municipio"),
            support.c.sexo.label("sexo"),
            support.c.age_bucket.label("age_bucket"),
        )
        .join(Period, support.c.period_id == Period.id)
        .where(period_condition)
        .group_by(support.c.cd_municipio, support.c.sexo, support.c.age_bucket)
        .subquery()
    )
    covered = exists(
        select(1).select_from(covered_subquery).where(
            covered_subquery.c.cd_municipio == modelled.c.cd_municipio,
            covered_subquery.c.sexo == modelled.c.sexo,
            covered_subquery.c.age_bucket == modelled.c.age_bucket,
        )
    )
    return select(
        func.count(),
        func.coalesce(func.sum(case((covered, 0), else_=1)), 0),
        func.coalesce(func.sum(case((covered, 0), else_=modelled.c.cells)), 0),
    ).select_from(modelled)


def db_counts(stratum):
    """Roll a stratum subquery up into the four figures the gate reasons about.

    The sums are cast explicitly. ``thin`` is a boolean expression, so without a cast the sum
    inherits the boolean type and collapses to a single flag: 2,787 thin strata would be
    reported as ``True``. Exposure is cast to float for the same reason, since the underlying
    column is an integer count and the gate states a share of it.
    """
    thin = cast(stratum.c.thin, Integer)
    exposure = cast(stratum.c.exposure, Float)
    return select(
        func.count(),
        func.coalesce(func.sum(thin), 0),
        func.coalesce(func.sum(exposure), 0.0),
        func.coalesce(func.sum(exposure * thin), 0.0),
    ).select_from(stratum)

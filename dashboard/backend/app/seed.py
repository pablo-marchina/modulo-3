import json
from datetime import date
from pathlib import Path

from sqlalchemy import func, select

from . import art7
from .auth import hash_password
from .confidentiality import assert_public_columns, assert_public_path
from .db import Base, get_engine, get_session_factory
from .models import ModelCard, Period, PlanMix, Potential, Segment, User

FIXTURE_PATH = Path(__file__).with_name("fixtures") / "synthetic_202507.json"

# Shortest password the CLI and the bootstrap admin accept; a one-character password is a
# guessing foothold, and the account may be an admin.
MIN_PASSWORD_LENGTH = 8

DISPLAY_NAMES = {
    "stratified_rate_benchmark": ("Stratified rate benchmark", "benchmark"),
    "poisson_regression": ("Poisson Regression", "linear"),
    "decision_tree": ("Decision Tree", "tree"),
    "random_forest": ("Random Forest", "ensemble"),
    "hgb_poisson": ("Histogram Gradient Boosting (Poisson)", "ensemble"),
    "gradient_boosting": ("Gradient Boosting", "ensemble"),
}


def _build_cards(records: list[dict], sealed: dict, recommended: str | None, reference_month: str) -> list[dict]:
    cards = []
    for record in records:
        model_id = record["model"]
        display_name, family = DISPLAY_NAMES.get(model_id, (model_id, "other"))
        metrics = sealed.get(model_id, {})
        cards.append(
            {
                "model_id": model_id,
                "display_name": display_name,
                "family": family,
                "role": record.get("role", "candidate"),
                "params": record.get("params") or {},
                "selection_metric": record.get(
                    "selection_metric", "exposure_weighted_mae"
                ),
                "cv_train_mae": record.get("cv_train_mae"),
                "cv_test_mae": record.get("cv_test_mae"),
                "cv_mae_std": record.get("cv_mae_std"),
                "train_validation_gap": record.get("train_validation_gap"),
                "delta_vs_benchmark": record.get("delta_vs_benchmark"),
                "selected": bool(record.get("selected")),
                "recommended": model_id == recommended,
                "sealed_exposure_weighted_mae": metrics.get("sealed_exposure_weighted_mae"),
                "sealed_event_count_mae": metrics.get("sealed_event_count_mae"),
                "sealed_poisson_deviance": metrics.get("sealed_poisson_deviance"),
                "sealed_mae": metrics.get("sealed_mae"),
                "sealed_rmse": metrics.get("sealed_rmse"),
                "sealed_r2": metrics.get("sealed_r2"),
                "config_version": str(reference_month),
            }
        )
    return cards


def load_model_cards_live() -> list[dict]:
    dev = json.loads(art7.dev_comparison_path().read_text(encoding="utf-8"))
    lock = json.loads(art7.holdout_lock_path().read_text(encoding="utf-8"))
    return _build_cards(
        dev["records"],
        lock.get("sealed_metrics") or {},
        (lock.get("holdout_decision") or {}).get("recommended_estimator"),
        lock.get("reference_month", "202507"),
    )


def load_model_cards_bundled() -> list[dict]:
    return json.loads(art7.BUNDLED_MODEL_CARDS.read_text(encoding="utf-8"))


def load_model_cards() -> list[dict]:
    if art7.results_dir_available():
        return load_model_cards_live()
    return load_model_cards_bundled()


def load_fixture() -> dict:
    assert_public_path(FIXTURE_PATH)
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    for row in data.get("potential", []):
        assert_public_columns(row.keys())
    for row in data.get("plan_mix", []):
        assert_public_columns(row.keys())
    return data


def has_model_cards(session) -> bool:
    return session.execute(select(func.count(ModelCard.id))).scalar_one() > 0


def has_periods(session) -> bool:
    return session.execute(select(func.count(Period.id))).scalar_one() > 0


def seed_model_cards(session) -> None:
    if has_model_cards(session):
        return
    for card in load_model_cards():
        session.add(ModelCard(**card))
    session.flush()


def seed_synthetic_fixture(session) -> None:
    if has_periods(session):
        return

    data = load_fixture()
    period_row = data["period"]
    period = Period(
        period_code=period_row["period_code"],
        label=period_row["label"],
        reference_month=date.fromisoformat(period_row["reference_month"]),
        source=period_row["source"],
        is_current=bool(period_row.get("is_current")),
    )
    session.add(period)
    session.flush()

    for row in data["potential"]:
        session.add(Potential(period_id=period.id, split="development", **row))
    for row in data["segments"]:
        session.add(Segment(period_id=period.id, **row))
    for row in data["plan_mix"]:
        session.add(PlanMix(period_id=period.id, **row))


def create_user(session, email: str, password: str, name: str = "", role: str = User.ROLE_VIEWER) -> User:
    """Create one account. Emails are case-insensitive; a duplicate is refused."""
    normalized = email.strip().lower()
    if not normalized or "@" not in normalized:
        raise ValueError(f"a valid email is required, got {email!r}")
    if not password:
        raise ValueError("a non-empty password is required")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"password must be at least {MIN_PASSWORD_LENGTH} characters")
    if role not in User.ROLES:
        raise ValueError(f"role must be one of {User.ROLES}, got {role!r}")
    existing = session.execute(
        select(User).where(func.lower(User.email) == normalized)
    ).scalar_one_or_none()
    if existing is not None:
        raise ValueError(f"a user with email {normalized} already exists")
    user = User(
        email=normalized,
        name=name or normalized,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    session.add(user)
    session.commit()
    return user


def ensure_bootstrap_admin(session) -> User | None:
    """Create the first admin from settings when the table is empty, so a deploy can log in.

    Does nothing unless ``BOOTSTRAP_ADMIN_EMAIL`` and ``BOOTSTRAP_ADMIN_PASSWORD`` are set and no
    account exists yet.
    """
    from .config import get_settings

    settings = get_settings()
    email = settings.bootstrap_admin_email.strip()
    if not email or not settings.bootstrap_admin_password:
        return None
    if session.execute(select(func.count(User.id))).scalar_one() > 0:
        return None
    return create_user(
        session, email, settings.bootstrap_admin_password, name="Bootstrap admin", role=User.ROLE_ADMIN
    )


def seed_database(session) -> None:
    from .config import get_settings

    seed_model_cards(session)
    if get_settings().seeds_synthetic:
        seed_synthetic_fixture(session)
    session.commit()


def bootstrap_sqlite() -> None:
    Base.metadata.create_all(get_engine())
    session = get_session_factory()()
    try:
        seed_database(session)
    finally:
        session.close()


def main() -> None:
    from .config import get_settings

    settings = get_settings()
    if settings.is_sqlite:
        Base.metadata.create_all(get_engine())
    session = get_session_factory()()
    try:
        seed_database(session)
        print("seed complete")
    finally:
        session.close()


if __name__ == "__main__":
    main()

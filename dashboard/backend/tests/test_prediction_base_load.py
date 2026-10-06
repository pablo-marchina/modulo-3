"""Load check (#228): the served predictions match the full prediction base.

The D4 prediction base (`scripts/build_prediction_base.py`, #230) is `scoring.py`'s output for the
whole July 2025 base, with truthful prediction origins. This check loads that full base into the
store and asserts every value the API serves matches it, so a scoring or loading drift is caught.
It needs the git-ignored base on disk, so it runs with the `dashboard-load` environment
(`pixi run -e dashboard-load dashboard-load-check`) and skips cleanly when the base is absent,
leaving the data-free CI suite green.
"""

import pytest

import load_neon


def _index_reference(rows):
    return {
        (row["cd_municipio"], row["category"], row["age_bucket"], row["sexo"]): row
        for row in rows
    }


def _assert_served_matches_reference(served, reference):
    ref = _index_reference(reference)
    assert served, "the API served no rows"
    for row in served:
        key = (row["cd_municipio"], row["category"], row["age_bucket"], row["sexo"])
        expected = ref.get(key)
        assert expected is not None, f"served row {key} is absent from the prediction base"
        assert row["predicted_rate_per_1000"] == pytest.approx(
            expected["predicted_rate_per_1000"], abs=1e-9
        ), f"rate drift at {key}"
        assert row["predicted_expected_events"] == pytest.approx(
            expected["predicted_expected_events"], abs=1e-9
        ), f"expected-events drift at {key}"
    assert len(served) == len(reference), "the store did not hold the full base"


def _load_base(session_factory, base_path):
    base = load_neon.read_prediction_base(base_path)
    rows = load_neon.rows_from_frame(base)
    session = session_factory()
    try:
        loaded = load_neon.load_into(session, rows)
    finally:
        session.close()
    assert loaded == len(base)
    return rows


def test_served_predictions_match_the_full_prediction_base(client, session_factory):
    pytest.importorskip("pandas")
    base_path = load_neon.PREDICTION_BASE_REL
    if not base_path.exists():
        pytest.skip("prediction base is not present; run `pixi run build-prediction-base`")

    reference = _load_base(session_factory, base_path)
    response = client.get("/potential", params={"period": "202507", "limit": 100000})
    assert response.status_code == 200
    assert int(response.headers["X-Total-Count"]) == len(reference)
    _assert_served_matches_reference(response.json(), reference)


def test_load_check_fails_on_an_injected_mismatch(client, session_factory):
    pytest.importorskip("pandas")
    base_path = load_neon.PREDICTION_BASE_REL
    if not base_path.exists():
        pytest.skip("prediction base is not present; run `pixi run build-prediction-base`")

    reference = _load_base(session_factory, base_path)
    # Corrupt the reference the served values are checked against: the check must refuse it, proving
    # the comparison is not vacuously true.
    reference[0] = dict(reference[0])
    reference[0]["predicted_rate_per_1000"] = reference[0]["predicted_rate_per_1000"] + 1.0

    served = client.get("/potential", params={"period": "202507", "limit": 100000}).json()
    with pytest.raises(AssertionError):
        _assert_served_matches_reference(served, reference)

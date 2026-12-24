# SPDX-License-Identifier: AGPL-3.0-only
"""Synthetic eligibility examples for #30. No runner or model calls."""

from dataclasses import asdict, fields, replace
from itertools import product

import pytest

from app.auth import ExecutionGrant
from app.diagnostic_evidence import (
    Binding,
    Eligibility,
    Observation,
    Outcome,
    evaluate,
    expected_binding,
)

REQUEST = dict(request_id="question-1", attempt_id="attempt-1", source_fingerprint="snapshot-1")
VERSION = "info511-lab3-q4-synthetic-v1"


def grant(**changes):
    return ExecutionGrant.model_validate(
        {
            "grant_ref": "a" * 64,
            "institution_id": "campus",
            "class_id": "section",
            "learner_id": "synthetic:1",
            "exercise_id": "info511-lab3-q4-synthetic",
            "exercise_version": VERSION,
            "mode": "study",
            "stance": "peer",
            "authorization": {
                "version": VERSION,
                "generation": "first",
                "policy_revision": 1,
                "allowed_pairs": [{"mode": "study", "stance": "peer"}],
            },
            **changes,
        }
    )


@pytest.fixture
def binding():
    result = expected_binding(grant(), **REQUEST)
    assert result is not None
    return result


def test_no_client_or_model_readiness(binding):
    record = Observation(binding, Outcome.CHECK_PASSED, 10)
    for claim in (
        None,
        "passed",
        {"goalMet": True},
        {"confidence": 1},
        asdict(record),
        {"schema_present": True, "unit_present": True},
    ):
        assert evaluate(binding, claim, now=1) is Eligibility.MISSING


@pytest.mark.parametrize("field", [f.name for f in fields(Binding)])
def test_every_binding_is_required(binding, field):
    other = replace(binding, **{field: 2 if field == "policy_revision" else "other"})
    assert (
        evaluate(binding, Observation(other, Outcome.CHECK_FAILED, 10), now=1) is Eligibility.STALE
    )


@pytest.mark.parametrize(
    "change",
    [
        {"mode": "teach"},
        {"stance": "control"},
        {"stance": "oracle"},
        {"purpose": "run"},
        {"exercise_id": "other"},
        {"exercise_version": "new"},
        {
            "authorization": {
                "version": VERSION,
                "generation": "first",
                "policy_revision": 1,
                "allowed_pairs": [],
            }
        },
    ],
)
def test_no_implicit_access(binding, change):
    current = expected_binding(grant(**change), **REQUEST)
    assert current is None
    assert (
        evaluate(current, Observation(binding, Outcome.CHECK_PASSED, 10), now=1)
        is Eligibility.STALE
    )


def test_changed_principal_or_policy(binding):
    record = Observation(binding, Outcome.CHECK_FAILED, 10)
    for current in (
        grant(class_id="elsewhere", grant_ref="b" * 64),
        grant(learner_id="synthetic:2", grant_ref="c" * 64),
        grant(authorization={**grant().authorization.model_dump(), "generation": "renewed"}),
        grant(authorization={**grant().authorization.model_dump(), "policy_revision": 2}),
    ):
        assert evaluate(expected_binding(current, **REQUEST), record, now=1) is Eligibility.STALE


@pytest.mark.parametrize("key", REQUEST)
def test_empty_context_cannot_bind(key):
    assert expected_binding(grant(), **{**REQUEST, key: " "}) is None


def test_bounded_observation_sequences(binding):
    # Independent truth table for the current snapshot. Earlier outcomes,
    # including duplicates or late arrivals, cannot change a later decision.
    table = {
        Outcome.CHECK_FAILED: Eligibility.ELIGIBLE,
        Outcome.CHECK_PASSED: Eligibility.ELIGIBLE,
        Outcome.UNAVAILABLE: Eligibility.UNAVAILABLE,
        Outcome.INCOMPLETE: Eligibility.MISSING,
    }
    for first, second, revoked, now in product(Outcome, Outcome, (False, True), (9, 10, 11)):
        assert evaluate(binding, Observation(binding, first, 10), now=8) is table[first]
        record = Observation(binding, second, 10)
        expected = Eligibility.STALE if revoked or now >= 10 else table[second]
        assert evaluate(None if revoked else binding, record, now=now) is expected


def test_late_result_and_duplicate_do_not_change_current_attempt(binding):
    old = Observation(binding, Outcome.CHECK_PASSED, 20)
    current = replace(binding, attempt_id="attempt-2")
    latest = Observation(current, Outcome.CHECK_FAILED, 20)
    assert [evaluate(current, record, now=10) for record in (latest, old, old, latest)] == [
        Eligibility.ELIGIBLE,
        Eligibility.STALE,
        Eligibility.STALE,
        Eligibility.ELIGIBLE,
    ]
    # Repeating evaluation is intentional. The evaluator never spends evidence.
    assert evaluate(current, latest, now=20) is Eligibility.STALE

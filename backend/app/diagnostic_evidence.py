# SPDX-License-Identifier: AGPL-3.0-only
"""Isolated #30 experiment. No HTTP input, storage, authorization or hint dispatch.

The caller owns provenance. Only a trusted server checker may issue an observation.
Never hydrate it from a client result or a model reply. Eligibility describes a
completed check, independent of correctness, and cannot authorize a release.
"""

from dataclasses import dataclass
from enum import Enum, auto

from .auth import ExecutionGrant


class Outcome(Enum):
    CHECK_PASSED = auto()
    CHECK_FAILED = auto()
    INCOMPLETE = auto()
    UNAVAILABLE = auto()


class Eligibility(Enum):
    MISSING = auto()
    UNAVAILABLE = auto()
    STALE = auto()
    ELIGIBLE = auto()


@dataclass(frozen=True, slots=True, repr=False)
class Binding:
    # grant_ref binds institution, class and learner. Snapshot only immutable
    # values, never the underlying grant's mutable allowed_pairs list.
    grant_ref: str
    exercise_id: str
    content_version: str
    generation: str
    policy_revision: int
    request_id: str
    attempt_id: str
    source_fingerprint: str
    validator_version: str


@dataclass(frozen=True, slots=True, repr=False)
class Observation:
    binding: Binding
    outcome: Outcome
    expires_at: int


def expected_binding(
    grant: ExecutionGrant,
    *,
    request_id: str,
    attempt_id: str,
    source_fingerprint: str,
) -> Binding | None:
    """Use a freshly rechecked grant for this synthetic study/peer example only."""
    if (
        grant.purpose != "tutor"
        or grant.exercise_id != "info511-lab3-q4-synthetic"
        or grant.exercise_version != "info511-lab3-q4-synthetic-v1"
        or grant.authorization.version != grant.exercise_version
        or (grant.mode, grant.stance) != ("study", "peer")
        or not grant.authorization.permits(grant.mode, grant.stance)
        or not all(
            isinstance(v, str) and v.strip() for v in (request_id, attempt_id, source_fingerprint)
        )
    ):
        return None
    return Binding(
        grant.grant_ref,
        grant.exercise_id,
        grant.exercise_version,
        grant.authorization.generation,
        grant.authorization.policy_revision,
        request_id,
        attempt_id,
        source_fingerprint,
        "tidy_source_cells-v1",
    )


def evaluate(expected: Binding | None, evidence: object, *, now: int) -> Eligibility:
    """Compare trusted snapshots at the supplied server time, without consuming."""
    if expected is None:
        return Eligibility.STALE
    if not isinstance(evidence, Observation):
        return Eligibility.MISSING
    if (
        evidence.binding != expected
        or type(evidence.expires_at) is not int
        or type(now) is not int
        or now >= evidence.expires_at
    ):
        return Eligibility.STALE
    if evidence.outcome is Outcome.UNAVAILABLE:
        return Eligibility.UNAVAILABLE
    if evidence.outcome in (Outcome.CHECK_PASSED, Outcome.CHECK_FAILED):
        return Eligibility.ELIGIBLE
    return Eligibility.MISSING

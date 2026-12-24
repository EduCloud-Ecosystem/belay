# SPDX-License-Identifier: AGPL-3.0-only
"""Server-only synthetic evidence. Explicit schema, no HTTP or provider calls."""

import hashlib
import json
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from enum import Enum, auto

from sqlalchemy import BigInteger, Column, MetaData, String, Table, select
from sqlalchemy.engine import Connection

from .auth import ExecutionGrant, recheck_grant
from .controls.ledger import Ledger
from .diagnostic_evidence import (
    Binding,
    Eligibility,
    Observation,
    Outcome,
    evaluate,
    expected_binding,
)
from .packs.datascience.inflation_evidence import observe

# Keep the experiment out of the application schema and normal migrations.
receipts = Table(
    "info511_diagnostic_receipts",
    MetaData(),
    Column("request", String(64), primary_key=True),
    Column("binding", String(64), nullable=False),
    Column("receipt", String(32), unique=True, nullable=False),
    Column("expires", BigInteger, nullable=False),
    Column("operation", String(64), unique=True),
)


@dataclass(frozen=True, repr=False)
class Attempt:
    request_id: str
    attempt_id: str
    csv_bytes: bytes


class State(Enum):
    READY = auto()
    MISSING = auto()
    UNAVAILABLE = auto()
    STALE = auto()
    CONSUMED = auto()
    RECOVERED = auto()
    CONFLICT = auto()


@dataclass(frozen=True)
class Result:
    state: State
    receipt: str | None = None


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class EvidenceStore:
    """The trusted reader returns the current server snapshot for this principal.

    Read through the supplied transaction and serialize changes with Ledger.
    Never use a submitted result, grant or client-selected historical revision.
    """

    def __init__(
        self,
        ledger: Ledger,
        current: Callable[[Connection, ExecutionGrant], Attempt | None],
        *,
        ttl_seconds: int,
    ):
        if type(ttl_seconds) is not int or ttl_seconds <= 0:
            raise ValueError("positive lifetime required")
        self.ledger = ledger
        self.current = current
        self.ttl = ttl_seconds

    def initialize(self) -> None:
        receipts.create(self.ledger.engine, checkfirst=True)

    def issue(self, grant: ExecutionGrant) -> Result:
        return self._apply(grant, None, None)

    def consume(self, grant: ExecutionGrant, receipt: str, operation_id: str) -> Result:
        if (
            not isinstance(receipt, str)
            or not receipt
            or not isinstance(operation_id, str)
            or not operation_id.strip()
        ):
            return Result(State.CONFLICT)
        return self._apply(grant, receipt, _digest(operation_id))

    def _apply(self, grant: ExecutionGrant, receipt: str | None, operation: str | None) -> Result:
        with self.ledger.transaction() as conn:
            recheck_grant(grant)
            if grant.purpose != "tutor" or (grant.mode, grant.stance) != ("study", "peer"):
                return Result(State.STALE)
            attempt = self.current(conn, grant)
            if attempt is None:
                return Result(State.MISSING)
            binding = expected_binding(
                grant,
                request_id=attempt.request_id,
                attempt_id=attempt.attempt_id,
                source_fingerprint=hashlib.sha256(attempt.csv_bytes).hexdigest(),
            )
            if binding is None:
                return Result(State.STALE)
            key = _digest([binding.grant_ref, binding.exercise_id, binding.request_id])
            fingerprint = _digest(asdict(binding))
            row = conn.execute(select(receipts).where(receipts.c.request == key)).one_or_none()
            if row is None:
                if receipt is not None:
                    return Result(State.STALE)
                return self._issue(conn, grant, binding, attempt, key, fingerprint)
            if row.binding != fingerprint or (receipt is not None and row.receipt != receipt):
                return Result(State.STALE)
            recheck_grant(grant)
            if row.operation is not None:
                if operation == row.operation:
                    return Result(State.RECOVERED, row.receipt)
                return Result(State.CONFLICT)
            if self.ledger.now(conn) >= row.expires:
                return Result(State.STALE)
            if operation is None:
                return Result(State.READY, row.receipt)
            if conn.scalar(select(receipts.c.receipt).where(receipts.c.operation == operation)):
                return Result(State.CONFLICT)
            updated = conn.execute(
                receipts.update()
                .where(
                    receipts.c.request == key,
                    receipts.c.operation.is_(None),
                    receipts.c.expires > self.ledger.now(conn),
                )
                .values(operation=operation)
            )
            if updated.rowcount != 1:
                return Result(State.STALE)
            return Result(State.CONSUMED, row.receipt)

    def _issue(
        self,
        conn: Connection,
        grant: ExecutionGrant,
        binding: Binding,
        attempt: Attempt,
        key: str,
        fingerprint: str,
    ) -> Result:
        outcome = observe(attempt.csv_bytes)
        if outcome is Outcome.UNAVAILABLE:
            return Result(State.UNAVAILABLE)
        if self.current(conn, grant) != attempt:
            return Result(State.STALE)
        recheck_grant(grant)
        now = int(self.ledger.now(conn))
        record = Observation(binding, outcome, now + self.ttl)
        if evaluate(binding, record, now=now) is not Eligibility.ELIGIBLE:
            return Result(State.MISSING)
        token = uuid.uuid4().hex
        conn.execute(
            receipts.insert().values(
                request=key, binding=fingerprint, receipt=token, expires=record.expires_at
            )
        )
        return Result(State.READY, token)

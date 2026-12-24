# SPDX-License-Identifier: AGPL-3.0-only
"""Exercise the real synthetic checker, authorization recheck and database locks."""

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, select

from app import auth
from app.controls.ledger import Ledger
from app.diagnostic_evidence import Outcome
from app.diagnostic_receipts import Attempt, EvidenceStore, State, receipts
from app.packs.datascience import inflation_evidence
from tests.test_diagnostic_evidence import VERSION, grant

HEADER = b"country,year,annual_inflation\n"
WRONG = HEADER + b"Example North,1993,99\n"
CORRECT = HEADER + b"".join(
    f"Example {country},{year},{value}\n".encode()
    for country, values in (
        ("North", ("1.25", "NA", "-2.5")),
        ("South", ("0", "3.125", "NA")),
        ("West", ("NA", "4.5", "6")),
    )
    for year, value in enumerate(values, 1993)
)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    # CI supplies a dedicated disposable database for its PostgreSQL leg.
    url = os.environ.get("CONTROL_TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/receipts.db"
    engine = create_engine(url)
    template = grant()
    member = auth.Membership(
        institution_id="campus",
        class_id="section",
        learner_id="synthetic:1",
        assignments={template.exercise_id: template.authorization},
    )
    authority = auth.Authorization(
        exercise_versions={template.exercise_id: VERSION}, subjects={"subject": [member]}
    )
    monkeypatch.setattr(auth, "_configuration", lambda: ("", authority))
    context = SimpleNamespace(
        engine=engine,
        authority=authority,
        member=member,
        now=100,
        grant=grant(grant_ref=auth._grant_ref("subject", member)),
        attempt=Attempt("request-private", "attempt-private", WRONG),
    )

    def open_store():
        return EvidenceStore(
            Ledger(engine, clock=lambda: context.now),
            lambda conn, g: context.attempt,
            ttl_seconds=10,
        )

    context.open_store = open_store
    context.store = open_store()
    context.store.initialize()
    try:
        yield context
    finally:
        with engine.begin() as conn:
            conn.execute(receipts.delete())
        engine.dispose()


@pytest.mark.parametrize(
    "content,outcome", [(CORRECT, Outcome.CHECK_PASSED), (WRONG, Outcome.CHECK_FAILED)]
)
def test_issue_retry_restart_and_lost_commit_response(lab, content, outcome):
    lab.attempt = replace(lab.attempt, csv_bytes=content)
    assert inflation_evidence.observe(content) is outcome
    store, g = lab.store, lab.grant
    first = store.issue(g)
    assert first.state is State.READY
    lab.now = 109
    assert store.issue(g) == first
    assert store.consume(g, "invented", "op").state is State.STALE
    assert store.consume(g, first.receipt, "op").state is State.CONSUMED
    lab.engine.dispose()
    restarted = lab.open_store()
    restarted.initialize()
    lab.now = 111
    recovered = restarted.consume(g, first.receipt, "op")
    assert recovered.state is State.RECOVERED and recovered.receipt == first.receipt
    assert restarted.consume(g, first.receipt, "other").state is State.CONFLICT
    assert restarted.issue(g).state is State.CONFLICT
    with lab.engine.connect() as conn:
        row = conn.execute(select(receipts)).one()
        assert row.expires == 110
        for raw in (
            "Example North",
            "request-private",
            "attempt-private",
            g.learner_id,
            g.grant_ref,
        ):
            assert raw not in repr(row)


@pytest.mark.parametrize(
    "claim",
    [
        b"",
        HEADER,
        b'{"goalMet":true}',
        b"prediction checked",
        HEADER + b"x,no,1",
        HEADER + b"x,1993,inf",
        b"x" * 65537,
    ],
)
def test_invalid_or_incomplete_attempt_never_issues(lab, claim):
    lab.attempt = replace(lab.attempt, csv_bytes=claim)
    assert lab.store.issue(lab.grant).state is State.MISSING
    with lab.engine.connect() as conn:
        assert not conn.execute(select(receipts)).all()


def test_checker_failure_then_recovery(lab, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(inflation_evidence, "SOURCE_SHA256", "changed")
        assert lab.store.issue(lab.grant).state is State.UNAVAILABLE
    assert lab.store.issue(lab.grant).state is State.READY


def test_expired_issue_cannot_be_refreshed(lab):
    store, g = lab.store, lab.grant
    token = store.issue(g).receipt
    lab.now = 110
    assert store.issue(g).state is State.STALE
    assert store.consume(g, token, "op").state is State.STALE


@pytest.mark.parametrize(
    "change", [{"csv_bytes": CORRECT}, {"request_id": "changed"}, {"attempt_id": "changed"}]
)
def test_stale_snapshot_denied(lab, change):
    token = lab.store.issue(lab.grant).receipt
    lab.attempt = replace(lab.attempt, **change)
    assert lab.store.consume(lab.grant, token, "op").state is State.STALE


def test_revoke_blocks_consumption_and_recovery(lab):
    store, g = lab.store, lab.grant
    token = store.issue(g).receipt
    for committed in (False, True):
        if committed:
            assert store.consume(g, token, "op").state is State.CONSUMED
        lab.authority.subjects.clear()
        with pytest.raises(HTTPException):
            store.consume(g, token, "op")
        lab.authority.subjects["subject"] = [lab.member]
    renewed = g.authorization.model_copy(update={"generation": "new"})
    lab.member.assignments[g.exercise_id] = renewed
    assert (
        store.consume(g.model_copy(update={"authorization": renewed}), token, "op").state
        is State.STALE
    )


def test_operation_cannot_move_between_receipts(lab):
    store, g = lab.store, lab.grant
    first = store.issue(g).receipt
    assert store.consume(g, first, "op").state is State.CONSUMED
    lab.attempt = Attempt("second", "second", CORRECT)
    second = store.issue(g).receipt
    assert first != second
    assert store.consume(g, second, "op").state is State.CONFLICT
    assert store.consume(g, second, "op2").state is State.CONSUMED


def test_rollback_before_commit_and_retry(lab):
    store, g = lab.store, lab.grant
    token = store.issue(g).receipt

    def interrupt(conn):
        raise RuntimeError("interrupt before commit")

    event.listen(lab.engine, "commit", interrupt)
    try:
        with pytest.raises(RuntimeError, match="interrupt before commit"):
            store.consume(g, token, "op")
    finally:
        event.remove(lab.engine, "commit", interrupt)
    assert lab.open_store().consume(g, token, "op").state is State.CONSUMED


@pytest.mark.parametrize("same", [True, False])
def test_concurrent_issue_and_consumption(lab, same):
    barrier = Barrier(2)

    def race(index):
        store = lab.open_store()
        barrier.wait(timeout=10)
        token = store.issue(lab.grant).receipt
        barrier.wait(timeout=10)
        return token, store.consume(lab.grant, token, "op" if same else str(index)).state

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(race, range(2))
    assert a[0] == b[0] and a[0]
    assert {a[1], b[1]} == {State.CONSUMED, State.RECOVERED if same else State.CONFLICT}


def test_authorized_other_section_cannot_replay(lab):
    token = lab.store.issue(lab.grant).receipt
    other = lab.member.model_copy(update={"class_id": "other"})
    lab.authority.subjects["subject"].append(other)
    grant2 = lab.grant.model_copy(
        update={"class_id": "other", "grant_ref": auth._grant_ref("subject", other)}
    )
    assert lab.store.consume(grant2, token, "op").state is State.STALE
    assert lab.store.consume(lab.grant, token, "op").state is State.CONSUMED
    assert lab.store.consume(grant2, token, "op").state is State.STALE


def test_change_during_verification_leaves_no_receipt(lab, monkeypatch):
    def change(*args):
        lab.attempt = replace(lab.attempt, attempt_id="new")
        return False, "incorrect"

    with monkeypatch.context() as patch:
        patch.setattr(inflation_evidence, "check_tidy", change)
        assert lab.store.issue(lab.grant).state is State.STALE
    assert lab.store.issue(lab.grant).state is State.READY


def test_lost_issue_response_after_restart_does_not_recheck_or_extend(lab, monkeypatch):
    issued = lab.store.issue(lab.grant)
    lab.engine.dispose()
    lab.now += 1
    monkeypatch.setattr(inflation_evidence, "SOURCE_SHA256", "offline")
    assert lab.open_store().issue(lab.grant) == issued
    lab.now += 9
    assert lab.open_store().issue(lab.grant).state is State.STALE

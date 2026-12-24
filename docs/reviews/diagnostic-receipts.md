# Synthetic INFO 511 evidence receipts

Issue #30, draft #32, starting at f673443 on codex/diagnostic-evidence-evaluator.
This isolated backend experiment has no route, startup migration, provider
dispatch, learner data, or effect on tutor policy.

## Trust and eligibility

The operator explicitly creates the experiment table in a disposable database.
The server supplies the authenticated execution grant and a trusted current-attempt
reader scoped to that principal, assignment and diagnostic request. The reader must
use the provided transaction and serialize snapshot changes through the same
ledger. Tests supply an in-memory synthetic snapshot. No production adapter exists.
The checker reads the current CSV bytes, never a model or client verdict.
The CSV is the source artifact here. This does not attest to notebook execution.

The synthetic source and tidy_check.py are preserved from
[Classroom 6116ec3](https://github.com/EduCloud-Ecosystem/belay-classroom/tree/6116ec3240b52f4d16b5b67ffa9e555341c8cf86/backend/app/packs/datascience).
The parser adapts classroom/csv_check.py and requires at least one parseable row.
Both correct and incorrect completed checks count. Malformed attempts are missing.
Checker outages or changed reference bytes give no receipt and permit a later retry.
Recheck the version binding when changing this predicate or either pinned input.

## Lifetime and recovery

The operator supplies a positive lifetime in seconds. Ten seconds is a test
example only. A request has one immutable binding. A changed artifact, new attempt
after issuance or expired receipt needs a fresh server request ID. Use unique,
stable operation IDs. A receipt alone is insufficient for access.

| Operation | Outcome |
| --- | --- |
| Retry issuance before expiry | Same receipt with the original deadline |
| First committed use | CONSUMED |
| Same operation after commit, even after expiry | RECOVERED historical result only, subject to current authority and binding |
| Different operation on used receipt or reused operation on another receipt | CONFLICT |
| Transaction abort before commit | Retry the same operation after rollback |
| Revoked grant, stale source or expired unused receipt | No use |

Only the first successful transaction changes consumption state. The ledger uses
SQLite BEGIN IMMEDIATE or PostgreSQL transaction locking. There are no external
side effects to replay. Recovery does not guarantee eventual hint delivery.
A future integration must atomically record the hint job with consumption and
retain final disclosure checks. No dispatch should follow a recovered result.

Storage contains opaque digests, random receipt IDs and expiry only. Keep spent
and expired rows for the disposable experiment so retries cannot reissue them.
Destroy that database after testing. Define retention, deletion, retry horizon,
non-gated support and the actual admission policy before any runtime integration.

## Verification

From backend run the diagnostic_evidence and diagnostic_receipts pytest modules
against SQLite and an isolated CONTROL_TEST_DATABASE_URL PostgreSQL database.
Include assignment_policy, job_assignment_policy and verification_availability
for the wider regression set. Run Ruff lint, format check and mypy. The issue
checkpoint records results. Revert the isolated change to remove the experiment.

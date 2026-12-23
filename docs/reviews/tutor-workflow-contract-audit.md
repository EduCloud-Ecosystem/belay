# Original tutor workflow: verification-first audit

## Scope and reviewed contract

Base: `449c9266b68570419fae874768c7b4e89c4d74d9` (published main).
Checkout: `/Users/gregchism/dev/.educloud-worktrees/belay-tutor-contract-audit`,
branch `codex/tutor-contract-audit`. The shared root remains at `79589b3` with
uncommitted curriculum, pilot, join-transfer and frontend work; none was copied
or edited. This audit excludes classroom orchestration, study instruments,
proposals, training, paid inference and deployments.

Design/source review precedes the test addition: `ARCHITECTURE.md`, `PRIVACY.md`,
`INSTRUCTOR_MODE.md`, `backend/app/agent/{orchestrator,planner,prompts,governance}.py`,
`backend/app/{schemas,auth,pedagogy}.py` and their existing tests.
Reuse: existing `run_turn`, deterministic governance, assignment checks and test
provider. Extend only the test layer with finite transition and failure cases;
replace no runtime components or languages. PR #27 belongs to Annabelle and edits
README/operator/quota material, not this test/record; it is left untouched.
No worker was launched in another checkout and no ownership was assumed over
uncommitted experiments.

Contracts actually present:

1. `study`/`teach` are pedagogical modes; `peer`/`oracle`/`control` are stances.
   They are not a practice-versus-assessment policy. HTTP authority must grant
   exact mode/stance pairs; a core function invocation is not an authenticated API.
2. Peer uses deterministic pack-supplied leak evidence on the final reply. Missing
   executable verification must stop release. Oracle deliberately allows solutions;
   control bypasses the tutoring loop. Do not eliminate these experimental controls.
3. Peer teach mode selects reciprocal explanation unless uncertainty produces
   abstention. Low self-evaluation confidence triggers bounded additional reasoning
   in peer and oracle; below the abstention threshold only peer abstains/flags.
   Equality with a threshold does not satisfy a strict below-threshold condition.
4. These checks establish branch behavior under supplied evidence, not whether the
   evidence is true, a claim is scientifically correct, or a learner benefits.

## Evidence matrix

| Requirement | Status | Exact source/tests and limitation |
| --- | --- | --- |
| Withhold full answers in peer; preserve oracle/control controls | Implemented but insufficiently independently verified in this pass | `agent/governance.py:check`, `agent/leak_profile.py:verify`, `test_stance.py::TestPeerStance`, `TestOracleStance`; existing adversarial mutation suite `test_adversarial_leak.py`. Current audit does not rerun the full real-container leak benchmark. |
| No release when verifier execution evidence is missing | Already implemented and independently tested | `packs/datascience/pack.py:leak_evidence`; `test_verification_availability.py`; new `test_missing_verifier_evidence_prevents_entry_point_release` injects timeout/unavailable results through actual `run_turn`, not only the predicate. |
| Learners must provide diagnostic evidence before hints | Missing specification/enforcement | `agent/prompts.py` requests diagnostic questions/next steps; `agent/planner.py:_rules_overlay` uses repeated-error and run signals. No durable evidence-admission protocol or threshold is defined. Prompt requests are not enforced learner-evidence prerequisites. Do not invent that policy here. |
| Allow peer hints and reciprocal explanations under existing modes | Already implemented and independently tested for routing; semantic quality insufficiently verified | `planner.py:_rules_overlay`, `prompts.py:TEACH_ADDENDUM`; new transition matrix invokes `run_turn` with synthetic hint responses in both modes. It proves selection/continuity, not hint usefulness or explanation correctness. |
| Uncertain claims trigger escalation | Already implemented and independently tested for bounded routing only | `orchestrator.py` escalation/abstention branches; new finite matrix checks 48 combinations: two modes, three stances, four confidence values, two escalation limits. Self-reported confidence remains an assumption, not an oracle for truth. |
| Human receives an uncertainty escalation | Missing/unverified external mechanism | `flag_escalate` is a response/trace label. `INSTRUCTOR_MODE.md` explicitly describes an instructor surface as pre-implementation. No human acknowledgement or delivery was exercised. That document's older no-auth baseline is stale against current `auth.py`; do not reuse it as a current security finding. |
| Authorization and assignment isolation | Already implemented and independently tested with synthetic authority | `auth.py:require_behavior/recheck_behavior`, `pedagogy.py:authorized_turn`; existing `test_assignment_policy.py`, `test_job_assignment_policy.py` exercise HTTP, saved/queued policy narrowing, revocation and cross-class denial. External Waypoint/Cairn freshness remains outside this audit (#22). |
| Practice/assessment-specific state machine | Not applicable to current approved interface; missing design for any proposed extension | `schemas.py:SolTurnRequest` accepts only study/teach and peer/oracle/control. No assessment mode is introduced or inferred from those labels. |
| Distress and academic-frustration distinction | Already implemented and independently tested in synthetic cases | `agent/distress.py`, `test_distress.py` includes academic-despair negative control; `test_affect.py` checks affect/rule precedence. No vocabulary or research instrument changed. |
| Learning effectiveness or real-user safety proven | Not applicable as a software proof claim | No real learners, hidden-solution output, model endpoint, production data, provider cost or learning measurement used. |

## Threat and assumption boundaries

Untrusted: browser-selected modes/stances, model prose/questions, provider verdicts,
client run evidence, retrieved passages. Trusted within these tests: synthetic
operator grants, registered domain-pack contract, scripted provider responses,
local process and test dependencies. Run-result claims in a supplied core payload
are not independently validated by this transition test. Current pack leak
heuristics/oracles can be incomplete; passing a finite matrix is not proof against
all disclosure strategies. Reference solutions are not emitted in this record.

The finite Cartesian-product matrix is exhaustive only for its listed inputs;
it is not a model-checking proof of the entire program. Existing oracle/control
cases act as negative controls. Fault injection exercises the real core entry
point; existing HTTP authorization cases exercise the API boundaries. Production
identity, external delivery to humans and deployed provider behavior are unverified.

## Verification and checkpoint

Commands from `backend/`, Python 3.12.13 in `/tmp/belay-tutor-audit-venv`:

- `DATABASE_URL=sqlite:// python -m pytest -q tests/test_tutor_transition_contract.py tests/test_assignment_policy.py tests/test_job_assignment_policy.py tests/test_verification_availability.py tests/test_distress.py tests/test_affect.py --junitxml=/tmp/belay-tutor-audit.xml`
- `DATABASE_URL=sqlite:// python -m pytest -q tests/test_tutor_transition_contract.py --junitxml=/tmp/belay-tutor-transition.xml` (includes the two fault cases added after the broader run began).
- `python -m ruff check tests/test_tutor_transition_contract.py`
- `python -m ruff format --check tests/test_tutor_transition_contract.py`

Results are appended after completion. Historical main CI is successful at this
exact base: https://github.com/EduCloud-Ecosystem/belay/actions/runs/43756714188 .
That is upstream evidence, not CI for this new test branch. No fresh full SQLite,
PostgreSQL, real-container suite, mypy or deployment acceptance is claimed here.
The test module, this audit record and the linked proposed next-step contracts are the intended changes.

Next concrete action: review this contract/test checkpoint. Before adding a
mandatory diagnostic-evidence workflow or a human-delivery mechanism, define its
admission events, evidence provenance, allowed hint transitions, timeout/recovery,
privacy and failure behavior. Keep any such proposal distinct from implemented
study/teach and stance controls, and from classroom integration issue #22.

Completed local evidence: broader selection **176 passed, zero failures/errors/skips**
(31.905 seconds); final transition/fault module **50 passed, zero failures/errors/skips**
(1.517 seconds). The selections overlap; do not sum them as unique tests.
Ruff lint and formatting passed for the added module, and `git diff --check` passed.
The first invocation used an incorrect relative output path and collected no new
module; the corrected invocations above produced the retained XML evidence. No
assertion, timeout, budget, permission or safety gate was weakened.

Checkpoint: base `449c9266b68570419fae874768c7b4e89c4d74d9`; intended files are
`backend/tests/test_tutor_transition_contract.py` and this record. Isolated test
installation succeeded from the three declared backend requirement files. Shared
root changes and PR #27 remain untouched. No runtime bug requiring a policy change
was established; this is a bounded test/contract addition for review.


## PR #29 review follow-up

Reviewed head `b2851d1b01f1217bcef5570ba77bd8820a8fa0b3`: both upstream
[PR CI](https://github.com/EduCloud-Ecosystem/belay/actions/runs/51432021491)
and [push CI](https://github.com/EduCloud-Ecosystem/belay/actions/runs/51431971727)
passed SQLite, PostgreSQL and quality. These are hosted checks on that head,
including the existing container acceptance, not additional independent local
runs or deployed behavior. They supplement the earlier evidence matrix's local
verification limits; the original run descriptions above remain historical.

Source review found no runtime change or confirmed runtime defect in this patch.
Two test-coverage findings were addressed:

1. Counting reasoner calls did not establish which effort was requested. The
   matrix now asserts the complete default/escalated effort sequence, including
   the zero-call control case and zero-escalation budget.
2. An exception alone did not establish absence of successful turn side effects.
   Fault tests now also assert no released-turn trace and unchanged learner state
   in the in-memory store. This does not claim SQL rollback or HTTP error-shape
   acceptance, which are separate boundaries.

Current local review rerun: **178 passed, zero failures/errors/skips** using the
same six-module selection above, with XML at `/tmp/belay-pr29-review.xml`.
The count includes the two entry-point fault cases absent when the original
176-case selection began. No totals are added across overlapping runs. The
changed module passed lint and formatting after the initial format check was
corrected; `git diff --check` passed. No runtime gate was weakened.

Concrete next steps are proposed in [tutor-contract-next-steps.md](tutor-contract-next-steps.md):
[diagnostic-evidence issue #30](https://github.com/EduCloud-Ecosystem/belay/issues/30)
and [human-escalation issue #31](https://github.com/EduCloud-Ecosystem/belay/issues/31).
Each specifies decisions, states, invariants, failure/negative controls and
sequenced synthetic acceptance. They remain proposals: neither creates an
assessment condition, changes a research instrument, grants instructor access,
or enables notification delivery. #22 remains the separate platform contract.

Handoff: keep PR #29 draft; review the proposed policies first, then implement
one isolated state/validator slice and its generated-event tests before wiring
runtime entry points. This follow-up changes only tests and documentation; no
full local backend rerun, live provider call, student data or deployment is claimed.

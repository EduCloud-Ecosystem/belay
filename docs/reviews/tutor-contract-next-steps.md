# Tutor contracts: proposed next implementation slices

Status: **proposal for review, not an enabled policy or a production contract**.
Linked from draft PR #29 and the original-workflow audit. These contracts address
the original tutor, not classroom orchestration (#22), a new assessment mode,
research instruments, or proof of learning effectiveness. Greg decides policy;
implementation remains unassigned until scope and the decisions below are agreed.

## Diagnostic evidence before a gated hint

Tracking: [#30](https://github.com/EduCloud-Ecosystem/belay/issues/30).

Reuse `auth.py` exact assignment grants, `pedagogy.py` checks, existing runner
results, and final governance. Extend only an explicitly selected peer workflow;
study/teach alone must not silently enable a new gate. Oracle/control experimental
semantics remain unchanged. The precise eligible mode/assignment policy is an open
decision, not inferred here.

Proposed states: `not_required`, `awaiting_evidence`, `ready`, `consumed`,
`unavailable`, `expired`. A tutor-generated request names the expected diagnostic
observation; it is not itself evidence. A server-side validator, not the model,
decides whether submitted evidence meets that bounded request.

Bind an evidence record to opaque learner/class/assignment/content version,
authorization generation/policy revision, request/attempt ID, source fingerprint,
validator version and expiry. A client `result`, model assertion, self-confidence
or pasted transcript cannot create `ready`. Trusted execution evidence and a
learner's prediction/explanation are different types; the latter may establish
participation, never automatically scientific correctness. Raw content cannot
enter research traces or logs. Retention requires explicit policy; prefer bounded
opaque references and content-free transition events.

Proposed invariants:

- Only `ready` under the same current bindings may admit one gated hint; consume
  atomically with an idempotent operation. Recovery does not dispatch again.
- Changed source/version/request requirements or narrowed/revoked authority
  invalidates readiness. Concurrent requests cannot spend the same evidence twice.
- Missing/invalid/expired evidence returns a bounded diagnostic request, not a
  gated hint. Validator outage remains `unavailable`, distinct from a learner
  failing to supply evidence. An outage must not become an infinite learner loop.
- Final deterministic disclosure governance still runs after any allowed hint.
  Evidence readiness never grants oracle access or relaxes withholding.

Decisions before runtime integration: what qualifies as an observation for the
first exercise, which hints are gated versus always-available orientation/support,
source binding, evidence lifetime/retention, outage/recovery experience, and the
exact allowed study/teach policy. Do not prescribe a new assessment condition.

Sequenced deliverables:

1. Agree one synthetic exercise's policy and examples (valid, insufficient,
   forged, stale and unavailable), including a non-gated support path.
2. Add an isolated deterministic reducer/validator and reference model. Generate
   event sequences including duplicates, reordered events, expiry and revocation;
   check invariants with property-based tests or bounded state enumeration.
3. Wire one opt-in path through actual authenticated HTTP and `run_turn`, including
   saved/queued recovery where applicable. Test zero provider dispatch for denied
   gated hints, no double consumption, cross-class rejection, and withholding
   even when evidence is valid. Use synthetic data and providers only.

Done means the agreed examples and invariants pass at real entry points, with
negative controls showing that forged readiness or bypassed consumption is caught.
No real learners, paid inference or rollout is part of these slices.

## Human escalation delivery and acknowledgement

Tracking: [#31](https://github.com/EduCloud-Ecosystem/belay/issues/31).

Reuse the existing peer abstention/`flag_escalate` result as a **request signal**.
Do not equate a model confidence score with factual uncertainty, the signal with
notification, or notification with a human response. Keep distress routing and
its IRB-owned vocabulary separate and unchanged.

Proposed states: `requested`, `queued`, `sent`, `acknowledged`, `resolved`,
`delivery_unknown`, `failed`, `expired`, `cancelled`. `sent` requires an adapter
receipt under its documented semantics; `acknowledged` requires an authorized
human action, not a transport success. Resolution is explicit and auditable.

Use an opaque escalation ID scoped to institution/class/assignment and original
authority. Default payload is a fixed non-content reason code and opaque context
reference: no verbatim learner text, hidden solutions, credentials, grades,
goals/reflections or distress category. Any private context retrieval needs a
separately approved instructor permission and retention policy; this proposal
creates neither. Research consent and conversation saving do not grant access.

Proposed invariants:

- Repeated submission of the same event is idempotent; an ID reused with different
  content/bindings is rejected. A retry after ambiguous delivery must query or
  reconcile, never assume no notification occurred.
- Authenticated authorized recipients alone may acknowledge or resolve. Cross-
  class reads/actions are denied; authority is rechecked at protected delivery
  and retrieval. Revocation does not erase audit history or silently reroute it.
- Missing configuration, failed delivery, unknown outcomes and expired queues
  remain visible states. Learner copy must never promise a human was notified or
  will respond when only `requested`/`queued`/`delivery_unknown` is known.
- Restart/retry preserves states and duplicate prevention. Acknowledgement does
  not automatically release an answer, restore tutoring grants or mark work graded.

Decisions before runtime integration: recipient authority/availability, safe
learner wording, acknowledgement/resolution meanings, retries/timeouts and
response expectations, retention/deletion, routing owner and permitted context.
No SLA, external recipient, transport credentials or production access is selected.

Sequenced deliverables:

1. Agree the state transitions, role matrix, payload whitelist and failure copy.
2. Implement a durable local outbox/state reducer with a synthetic adapter only.
   Fault-inject crash-before-send, crash-after-send-before-receipt, duplicate
   receipt/action, delayed acknowledgement, revocation and restart.
3. Test through the real authenticated tutor/escalation entry point with synthetic
   roles. Check unavailable and ambiguous delivery never read as acknowledgement;
   inspect traces/logs for content exclusion and preserve support/abstention behavior.

Done means bounded transition/model tests, restart and ambiguity recovery, role
isolation and learner-visible failure states pass. Live messaging, access grants,
provider spend and deployment remain outside this draft.

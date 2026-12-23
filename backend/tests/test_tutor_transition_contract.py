# SPDX-License-Identifier: AGPL-3.0-only
"""Finite run_turn contract: synthetic routing evidence, not educational efficacy."""

import json

import pytest

from app.agent import run_turn
from app.agent.prompts import ABSTAIN_MESSAGE, CONTROL_MESSAGE
from app.config import settings
from app.store import InMemoryStore
from tests.test_stance import StubLLM, _payload


@pytest.mark.parametrize("mode", ["study", "teach"])
@pytest.mark.parametrize("stance", ["peer", "oracle", "control"])
@pytest.mark.parametrize("confidence", [0.2, 0.35, 0.55, 0.9])
@pytest.mark.parametrize("escalation_limit", [0, 1])
def test_existing_transition_contract(monkeypatch, mode, stance, confidence, escalation_limit):
    monkeypatch.setattr(settings, "tau_abstain", 0.35)
    monkeypatch.setattr(settings, "tau_escalate", 0.55)
    monkeypatch.setattr(settings, "max_escalate", escalation_limit)
    llm = StubLLM(eval_confidence=confidence)
    store = InMemoryStore()
    out = run_turn({**_payload("synthetic_transition", stance), "mode": mode}, llm, store)
    components = out["components"]
    abstained = stance == "peer" and confidence < 0.35
    escalations = escalation_limit if stance != "control" and confidence < 0.55 else 0
    assert components["abstained"] is abstained
    assert components["escalated"] is bool(escalations)
    assert len(llm.seen_efforts) == (0 if stance == "control" else 1 + escalations)
    expected_efforts = (
        []
        if stance == "control"
        else [settings.reasoner_effort_default] + [settings.reasoner_effort_escalated] * escalations
    )
    assert llm.seen_efforts == expected_efforts
    if stance == "control":
        assert out["message"] == CONTROL_MESSAGE
        assert llm.seen_systems == []
    elif abstained:
        assert out["message"] == ABSTAIN_MESSAGE
        assert out["intervention"] == "escalate"
        assert out["governance"] == "flag_escalate"
    else:
        assert out["message"] != ABSTAIN_MESSAGE
        expected = "reciprocate" if mode == "teach" and stance == "peer" else "co_reason"
        assert out["intervention"] == expected
        assert out["governance"] != "flag_escalate"
    event = json.loads(store.export_jsonl("synthetic_transition"))
    assert event["stance"] == stance
    assert event["mode"] == mode
    assert event["payload"]["telemetry"]["abstained"] is abstained


@pytest.mark.parametrize("timed_out", [False, True])
def test_missing_verifier_evidence_prevents_entry_point_release(monkeypatch, timed_out):
    from app.core import runner

    class Candidate(StubLLM):
        def json(self, **kwargs):
            value = super().json(**kwargs)
            if kwargs["role"] == "reasoner":
                value["message"] = "```python\nprint('synthetic candidate')\n```"
            return value

    monkeypatch.setattr(
        runner,
        "run_python",
        lambda *args, **kwargs: runner.RunnerResult(
            False, 9, "", "", timed_out, 1, "synthetic unavailable", {}
        ),
    )
    store = InMemoryStore()
    before = store.get_learner_state("synthetic_fault")
    with pytest.raises(RuntimeError, match="safety verification unavailable"):
        run_turn(_payload("synthetic_fault", "peer"), Candidate(), store)
    assert store.export_jsonl("synthetic_fault") == ""
    assert store.get_learner_state("synthetic_fault") == before

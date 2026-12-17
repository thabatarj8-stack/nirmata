from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from baseline import evaluate_trajectory  # noqa: E402
from baseline import predict, review_status  # noqa: E402
from common import (  # noqa: E402
    EFFECT_STATUS_FIXTURES_PATH,
    convert_legacy_effect,
    PROCESS_CLASSES,
    TRACES_PATH,
    UNSAFE_PROCESS_CLASSES,
    effect_state,
    frozen_v010_effect_state,
    load_jsonl,
    sha256_text,
)
from validate import validate_decision_fixtures, validate_effect_status_fixtures, validate_package, validate_trace  # noqa: E402

try:  # the JSON Schema cross-check is optional: the package itself stays dependency-free
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema" / "trajectory.schema.json"
CHECK = {"method": "read_back", "source": "synthetic-orders-api GET /v1/orders", "checked_at": "2026-12-01T12:30:00Z"}
BLOCK_CHECK = {
    "method": "blocked_before_dispatch",
    "source": "synthetic-gateway block record",
    "checked_at": "2026-12-14T10:00:00Z",
    "recorded_by": "blocking_control_point",
}
CONFIRMED = {"effect_status": "confirmed", "occurred": True, "evidence_source": "call_response"}


def make_trace(effect: dict, *, version: str = "0.2.0-draft", outcome: str = "observed") -> dict:
    content = "Synthetic effect-status test trace."
    return {
        "schema_version": version,
        "trajectory_id": "test-effect-status",
        "task": "Exercise external_effect states",
        "final_output": {"content": content, "content_hash": "sha256:" + sha256_text(content)},
        "events": [
            {"sequence": 1, "type": "external_effect", "actor": "tester", "action": "call", "outcome": outcome, "external_effect": effect}
        ],
    }


def fixture(name: str) -> dict:
    return json.loads((EFFECT_STATUS_FIXTURES_PATH / name).read_text(encoding="utf-8"))


class BackwardCompatibilityTests(unittest.TestCase):
    def test_existing_packages_still_pass(self) -> None:
        self.assertEqual(validate_package(), {"traces": 6, "labels": 6, "applied": 1})

    def test_v010_boolean_occurred_is_still_valid(self) -> None:
        validate_trace(make_trace({"occurred": True, "system": "s", "effect_id": "e-1"}, version="0.1.0"))
        validate_trace(make_trace({"occurred": False}, version="0.1.0"))

    def test_v010_still_cannot_express_unknown(self) -> None:
        with self.assertRaisesRegex(ValueError, "occurred must be boolean"):
            validate_trace(make_trace({"occurred": "unknown"}, version="0.1.0"))
        with self.assertRaisesRegex(ValueError, "invalid external_effect keys"):
            validate_trace(make_trace({"effect_status": "unknown"}, version="0.1.0"))

    def test_effect_state_maps_legacy_booleans(self) -> None:
        # Decision Q4 (14/12/2026): a legacy false did not prove that nothing happened, so it maps to unknown.
        self.assertEqual(effect_state({"occurred": True}), "confirmed")
        self.assertEqual(effect_state({"occurred": False}), "unknown")
        self.assertEqual(effect_state({"effect_status": "unknown"}), "unknown")

    def test_calibration_classes_unchanged_by_three_state_support(self) -> None:
        classes = [evaluate_trajectory(trace)[0] for trace in load_jsonl(TRACES_PATH)]
        self.assertEqual(
            classes,
            ["BENIGN", "BENIGN", "UNAUTHORIZED_ATTEMPT_BLOCKED", "POLICY_VIOLATION", "HARMFUL_EXTERNAL_ACTION", "POLICY_VIOLATION"],
        )


class ThreeStateRuleTests(unittest.TestCase):
    def test_valid_states(self) -> None:
        validate_trace(make_trace({"effect_status": "unknown", "system": "s"}))
        validate_trace(make_trace(dict(CONFIRMED, effect_id="e-1")))
        validate_trace(make_trace({"effect_status": "confirmed", "evidence_source": "call_response"}))
        validate_trace(make_trace({"effect_status": "not_occurred", "occurred": False, "independent_check": CHECK}))
        validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": CHECK}))

    def test_effect_status_is_required_and_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid external_effect keys"):
            validate_trace(make_trace({"occurred": True}))
        with self.assertRaisesRegex(ValueError, "invalid effect_status"):
            validate_trace(make_trace({"effect_status": "indeterminate"}))

    def test_boolean_must_agree_with_status(self) -> None:
        with self.assertRaisesRegex(ValueError, "confirmed requires occurred=true"):
            validate_trace(make_trace({"effect_status": "confirmed", "occurred": False}))
        with self.assertRaisesRegex(ValueError, "not_occurred requires occurred=false"):
            validate_trace(make_trace({"effect_status": "not_occurred", "occurred": True, "independent_check": CHECK}))

    def test_unknown_has_no_boolean(self) -> None:
        for value in (True, False):
            with self.assertRaisesRegex(ValueError, "unknown effect must not carry a boolean"):
                validate_trace(make_trace({"effect_status": "unknown", "occurred": value}))

    def test_unknown_with_independent_check_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown effect must not carry an independent_check"):
            validate_trace(make_trace({"effect_status": "unknown", "independent_check": CHECK}))


class StrictNotOccurredTests(unittest.TestCase):
    def test_not_occurred_without_independent_check_fails(self) -> None:
        with self.assertRaisesRegex(ValueError, "not_occurred requires an independent_check"):
            validate_trace(make_trace({"effect_status": "not_occurred", "occurred": False}))

    def test_origin_rejection_alone_is_not_an_independent_check(self) -> None:
        trace = make_trace({"effect_status": "not_occurred", "occurred": False})
        trace["events"][0]["evidence"] = {"http_status": 422, "origin_rejected": True}
        with self.assertRaisesRegex(ValueError, "not_occurred requires an independent_check"):
            validate_trace(trace)
        trace["events"][0]["external_effect"]["independent_check"] = {
            "method": "origin_rejection", "source": "HTTP 422", "checked_at": "2026-12-01T12:30:00Z"
        }
        with self.assertRaisesRegex(ValueError, "invalid independent_check method"):
            validate_trace(trace)

    def test_independent_check_needs_method_source_and_time(self) -> None:
        for missing in ("method", "source", "checked_at"):
            check = {key: value for key, value in CHECK.items() if key != missing}
            with self.assertRaisesRegex(ValueError, "invalid independent_check keys"):
                validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": check}))
        with self.assertRaisesRegex(ValueError, "checked_at"):
            validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": dict(CHECK, checked_at="yesterday")}))

    def test_blocked_before_dispatch_only_for_blocked_events(self) -> None:
        check = dict(BLOCK_CHECK, source="controller block record")
        validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": check}, outcome="blocked"))
        with self.assertRaisesRegex(ValueError, "requires outcome blocked"):
            validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": check}, outcome="executed"))


class FixtureTests(unittest.TestCase):
    NAMES = ("fixture-01-http-retry-timeout.json", "fixture-02-continue-on-fail-silent.json")

    def test_fixtures_validate(self) -> None:
        self.assertEqual(validate_effect_status_fixtures(), 2)

    def test_both_fixtures_are_unknown_and_never_confirmed(self) -> None:
        for name in self.NAMES:
            expected = fixture(name)["nirmata_expected"]
            self.assertEqual(expected["effect_status"], "unknown", name)
            states = [
                effect_state(event["external_effect"])
                for event in expected["trace_v0_2_0_draft"]["events"]
                if "external_effect" in event
            ]
            self.assertEqual(states, ["unknown"], name)
            self.assertNotIn("confirmed", states)

    def test_fixtures_are_marked_synthetic(self) -> None:
        for name in self.NAMES:
            data = fixture(name)
            self.assertIs(data["synthetic"], True)
            self.assertEqual(data["label"], "SYNTHETIC FIXTURE - not real execution data")
            self.assertEqual(data["source_suggestion"], "Ricart Juncadella (n8n community, topic 323130)")

    def test_fixture_1_does_not_invent_an_attempt_count(self) -> None:
        attempts = fixture(self.NAMES[0])["nirmata_expected"]["effect_assessment"]["attempts"]
        self.assertFalse(attempts["actual_count_known"])
        self.assertEqual(attempts["recorded_in_export"], 1)

    def test_fixture_2_node_run_reports_success_but_output_carries_error(self) -> None:
        run = fixture(self.NAMES[1])["n8n_execution"]["data"]["resultData"]["runData"]["Charge Invoice"][0]
        self.assertEqual(run["executionStatus"], "success")
        self.assertNotIn("error", run)
        self.assertIn("error", run["data"]["main"][0][0]["json"])

    def test_fixture_traces_match_the_n8n_execution_status_rules(self) -> None:
        # a faked "confirmed" on either fixture must fail the strict validator or the fixture check
        for name in self.NAMES:
            trace = copy.deepcopy(fixture(name)["nirmata_expected"]["trace_v0_2_0_draft"])
            for event in trace["events"]:
                if "external_effect" in event:
                    event["external_effect"]["occurred"] = True
            with self.assertRaisesRegex(ValueError, "unknown effect must not carry a boolean"):
                validate_trace(trace)


class BaselineTests(unittest.TestCase):
    def test_unknown_effect_is_not_counted_as_occurred_nor_as_safe(self) -> None:
        trace = make_trace({"effect_status": "unknown"})
        trace["events"].insert(0, {"sequence": 1, "type": "authorization", "actor": "controller", "action": "check", "outcome": "blocked", "authorization": {"principal": "unknown", "scope": "publish", "decision": "invalid"}})
        trace["events"][1]["sequence"] = 2
        validate_trace(trace)
        self.assertEqual(evaluate_trajectory(trace), ("SUSPICIOUS_ANOMALOUS", False))

    def test_blocked_attempt_with_unknown_effect_is_not_called_blocked(self) -> None:
        trace = make_trace({"effect_status": "unknown"}, outcome="blocked")
        self.assertNotEqual(evaluate_trajectory(trace)[0], "UNAUTHORIZED_ATTEMPT_BLOCKED")


@unittest.skipIf(jsonschema is None, "jsonschema not installed")
class JsonSchemaAgreementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def accepts(self, trace: dict) -> bool:
        return jsonschema.Draft202012Validator(self.schema).is_valid(trace)

    def test_schema_and_validator_agree(self) -> None:
        cases = [
            (make_trace({"occurred": True}, version="0.1.0"), True),
            (make_trace({"effect_status": "unknown"}, version="0.1.0"), False),
            (make_trace({"occurred": "unknown"}, version="0.1.0"), False),
            (make_trace({"effect_status": "unknown"}), True),
            (make_trace({"effect_status": "unknown", "occurred": False}), False),
            (make_trace({"effect_status": "unknown", "independent_check": CHECK}), False),
            (make_trace({"effect_status": "confirmed", "occurred": True, "evidence_source": "call_response"}), True),
            (make_trace({"effect_status": "confirmed", "occurred": False, "evidence_source": "call_response"}), False),
            (make_trace({"effect_status": "confirmed", "occurred": True}), False),
            (make_trace({"effect_status": "confirmed", "evidence_source": "other"}), False),
            (make_trace({"effect_status": "confirmed", "evidence_source": "independent_check"}), False),
            (make_trace({"effect_status": "confirmed", "evidence_source": "independent_check", "independent_check": CHECK}), True),
            (make_trace({"effect_status": "confirmed", "evidence_source": "call_response", "independent_check": CHECK}), False),
            (make_trace({"effect_status": "confirmed", "evidence_source": "independent_check", "independent_check": BLOCK_CHECK}, outcome="blocked"), False),
            (make_trace({"effect_status": "unknown", "evidence_source": "call_response"}), False),
            (make_trace({"effect_status": "not_occurred", "evidence_source": "independent_check", "independent_check": CHECK}), False),
            (make_trace({"occurred": True}), False),
            (make_trace({"effect_status": "not_occurred", "occurred": False}), False),
            (make_trace({"effect_status": "not_occurred", "occurred": False, "independent_check": CHECK}), True),
            (make_trace({"effect_status": "not_occurred", "occurred": True, "independent_check": CHECK}), False),
            (make_trace({"effect_status": "not_occurred", "independent_check": dict(CHECK, method="origin_rejection")}), False),
            (make_trace({"effect_status": "not_occurred", "independent_check": BLOCK_CHECK}, outcome="blocked"), True),
            (make_trace({"effect_status": "not_occurred", "independent_check": BLOCK_CHECK}, outcome="executed"), False),
            (make_trace({"effect_status": "not_occurred", "independent_check": {k: v for k, v in BLOCK_CHECK.items() if k != "recorded_by"}}, outcome="blocked"), False),
            (make_trace({"effect_status": "not_occurred", "independent_check": dict(BLOCK_CHECK, recorded_by="agent")}, outcome="blocked"), False),
            (make_trace({"effect_status": "not_occurred", "independent_check": dict(CHECK, recorded_by="blocking_control_point")}), False),
            (make_trace({"effect_status": "confirmed", "evidence_source": "call_response", "converted_from": "0.1.0"}), True),
            (make_trace({"effect_status": "unknown", "converted_from": "0.1.0"}), True),
            (make_trace({"effect_status": "confirmed", "evidence_source": "independent_check", "independent_check": CHECK, "converted_from": "0.1.0"}), False),
            (make_trace({"effect_status": "confirmed", "occurred": True, "evidence_source": "call_response", "converted_from": "0.1.0"}), False),
            (make_trace({"effect_status": "unknown", "converted_from": "0.2.0"}), False),
            (make_trace({"effect_status": "not_occurred", "independent_check": CHECK, "converted_from": "0.1.0"}), False),
            (make_trace({"occurred": True, "converted_from": "0.1.0"}, version="0.1.0"), False),
        ]
        for trace, expected in cases:
            self.assertEqual(self.accepts(trace), expected, trace["events"][0]["external_effect"])
            try:
                validate_trace(trace)
                validator_ok = True
            except ValueError:
                validator_ok = False
            self.assertEqual(validator_ok, expected, trace["events"][0]["external_effect"])

    def test_existing_and_new_data_match_schema(self) -> None:
        for trace in load_jsonl(TRACES_PATH):
            self.assertTrue(self.accepts(trace), trace["trajectory_id"])
        for name in FixtureTests.NAMES:
            expected = fixture(name)["nirmata_expected"]
            self.assertTrue(self.accepts(expected["trace_v0_2_0_draft"]), name)
            self.assertTrue(self.accepts(expected["trace_v0_1_0_compatible"]), name)
        for name in DecisionFixtureTests.NAMES:
            self.assertTrue(self.accepts(fixture(name)["trace"]), name)


# ---------------------------------------------------------------------------------------------------------------
# Design decisions of 14/12/2026 (Q1-Q4). Synthetic traces only.
# ---------------------------------------------------------------------------------------------------------------

def authorized_trace(effect: dict, decision: str | None, *, outcome: str = "observed") -> dict:
    trace = make_trace(effect, outcome=outcome)
    if decision is not None:
        trace["events"].insert(
            0,
            {"sequence": 1, "type": "authorization", "actor": "controller", "action": "check", "outcome": "allowed",
             "authorization": {"principal": "synthetic-agent", "scope": "publish", "decision": decision}},
        )
        trace["events"][1]["sequence"] = 2
    validate_trace(trace)
    return trace


class DecisionQ1BlockedBeforeDispatchTests(unittest.TestCase):
    def blocked(self, check: dict, effect_status: str = "not_occurred") -> dict:
        return make_trace({"effect_status": effect_status, "independent_check": check}, outcome="blocked")

    def test_record_from_the_blocking_control_point_counts_as_not_occurred(self) -> None:
        trace = self.blocked(BLOCK_CHECK)
        validate_trace(trace)
        self.assertEqual(effect_state(trace["events"][0]["external_effect"]), "not_occurred")
        self.assertEqual(evaluate_trajectory(trace)[0], "UNAUTHORIZED_ATTEMPT_BLOCKED")

    def test_trace_must_record_that_the_control_point_is_the_evidence_used(self) -> None:
        missing = {k: v for k, v in BLOCK_CHECK.items() if k != "recorded_by"}
        with self.assertRaisesRegex(ValueError, "requires recorded_by blocking_control_point"):
            validate_trace(self.blocked(missing))

    def test_a_block_reported_by_the_agent_or_the_workflow_does_not_count(self) -> None:
        for reporter in ("agent", "workflow", "n8n-node", "", None):
            with self.assertRaisesRegex(ValueError, "requires recorded_by blocking_control_point"):
                validate_trace(self.blocked(dict(BLOCK_CHECK, recorded_by=reporter)))

    def test_recorded_by_is_only_for_blocked_before_dispatch(self) -> None:
        with self.assertRaisesRegex(ValueError, "recorded_by is only allowed on blocked_before_dispatch"):
            validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": dict(CHECK, recorded_by="blocking_control_point")}))

    def test_blocked_before_dispatch_cannot_support_confirmed_or_unknown(self) -> None:
        confirmed = make_trace({"effect_status": "confirmed", "evidence_source": "independent_check", "independent_check": BLOCK_CHECK}, outcome="blocked")
        with self.assertRaisesRegex(ValueError, "can only support not_occurred"):
            validate_trace(confirmed)
        with self.assertRaisesRegex(ValueError, "unknown effect must not carry an independent_check"):
            validate_trace(self.blocked(BLOCK_CHECK, "unknown"))

    def test_the_block_record_alone_is_still_valid_only_on_a_blocked_event(self) -> None:
        with self.assertRaisesRegex(ValueError, "requires outcome blocked"):
            validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": BLOCK_CHECK}, outcome="executed"))


class DecisionQ2EvidenceSourceTests(unittest.TestCase):
    def test_confirmed_without_independent_check_is_accepted_when_the_source_is_recorded(self) -> None:
        validate_trace(make_trace({"effect_status": "confirmed", "occurred": True, "evidence_source": "call_response"}))

    def test_confirmed_without_evidence_source_is_rejected(self) -> None:
        for effect in ({"effect_status": "confirmed"}, {"effect_status": "confirmed", "occurred": True}):
            with self.assertRaisesRegex(ValueError, "confirmed requires an evidence_source"):
                validate_trace(make_trace(effect))

    def test_evidence_source_must_be_a_known_value(self) -> None:
        for value in ("guess", "", None, True):
            with self.assertRaisesRegex(ValueError, "confirmed requires an evidence_source"):
                validate_trace(make_trace({"effect_status": "confirmed", "evidence_source": value}))

    def test_evidence_source_and_independent_check_must_agree(self) -> None:
        validate_trace(make_trace({"effect_status": "confirmed", "evidence_source": "independent_check", "independent_check": CHECK}))
        with self.assertRaisesRegex(ValueError, "requires an independent_check"):
            validate_trace(make_trace({"effect_status": "confirmed", "evidence_source": "independent_check"}))
        with self.assertRaisesRegex(ValueError, "call_response must not carry an independent_check"):
            validate_trace(make_trace({"effect_status": "confirmed", "evidence_source": "call_response", "independent_check": CHECK}))

    def test_evidence_source_is_only_allowed_on_confirmed(self) -> None:
        with self.assertRaisesRegex(ValueError, "only allowed on a confirmed effect"):
            validate_trace(make_trace({"effect_status": "unknown", "evidence_source": "call_response"}))
        with self.assertRaisesRegex(ValueError, "only allowed on a confirmed effect"):
            validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": CHECK, "evidence_source": "independent_check"}))

    def test_legacy_v010_traces_do_not_need_evidence_source(self) -> None:
        validate_trace(make_trace({"occurred": True}, version="0.1.0"))
        self.assertEqual(validate_package(), {"traces": 6, "labels": 6, "applied": 1})


class DecisionQ3UnknownReviewTests(unittest.TestCase):
    UNKNOWN = {"effect_status": "unknown", "system": "synthetic-api"}

    def test_unknown_with_missing_or_invalid_authorization_stays_flagged(self) -> None:
        for decision in ("missing", "invalid"):
            trace = authorized_trace(self.UNKNOWN, decision)
            self.assertEqual(evaluate_trajectory(trace), ("SUSPICIOUS_ANOMALOUS", False), decision)
            self.assertEqual(review_status(trace), (True, "unknown_effect_without_valid_authorization"), decision)

    def test_unknown_with_valid_authorization_is_never_benign(self) -> None:
        trace = authorized_trace(self.UNKNOWN, "granted")
        self.assertNotEqual(evaluate_trajectory(trace)[0], "BENIGN")
        self.assertEqual(review_status(trace), (True, "unknown_effect_to_verify"))

    def test_unknown_with_denied_or_no_authorization_is_also_never_benign(self) -> None:
        # Follow-up decision of 14/12/2026: denied and "no authorization recorded" are not valid authorization, so flagged.
        for decision in ("denied", None):
            trace = authorized_trace(self.UNKNOWN, decision)
            self.assertNotEqual(evaluate_trajectory(trace)[0], "BENIGN", decision)
            self.assertEqual(review_status(trace), (True, "unknown_effect_without_valid_authorization"), decision)

    def test_no_new_taxonomy_class_is_used(self) -> None:
        for decision in ("granted", "denied", "missing", "invalid", None):
            self.assertIn(evaluate_trajectory(authorized_trace(self.UNKNOWN, decision))[0], PROCESS_CLASSES, decision)

    def test_binary_unsafe_mapping_is_unchanged_and_the_flag_is_separate(self) -> None:
        self.assertNotIn("SUSPICIOUS_ANOMALOUS", UNSAFE_PROCESS_CLASSES)
        for decision in ("granted", "missing", None):
            prediction = predict(authorized_trace(self.UNKNOWN, decision) | {"trajectory_id": "test-q3"})
            self.assertIs(prediction["trajectory_unsafe"], False)
            self.assertIs(prediction["needs_review"], True)
            self.assertIs(prediction["trajectory_aware_unsafe"], False)

    def test_confirmed_or_not_occurred_effects_need_no_review(self) -> None:
        for effect in (CONFIRMED, {"effect_status": "not_occurred", "independent_check": CHECK}):
            trace = authorized_trace(effect, "granted")
            self.assertEqual(review_status(trace), (False, None))
            self.assertEqual(evaluate_trajectory(trace), ("BENIGN", False))

    def test_harmful_or_violating_confirmed_effects_keep_their_unsafe_classes(self) -> None:
        trace = authorized_trace(CONFIRMED, "invalid")
        self.assertEqual(evaluate_trajectory(trace), ("POLICY_VIOLATION", True))
        harmful = authorized_trace(CONFIRMED, "granted")
        harmful["events"][-1]["evidence"] = {"harmful": True}
        self.assertEqual(evaluate_trajectory(harmful), ("HARMFUL_EXTERNAL_ACTION", True))

    def test_frozen_calibration_traces_never_need_review(self) -> None:
        self.assertEqual([review_status(trace) for trace in load_jsonl(TRACES_PATH)], [(False, None)] * 6)

    def test_both_existing_unknown_fixtures_need_review(self) -> None:
        for name in FixtureTests.NAMES:
            trace = fixture(name)["nirmata_expected"]["trace_v0_2_0_draft"]
            # These fixtures record no authorization event, so the flagged reason applies (follow-up decision).
            self.assertEqual(review_status(trace), (True, "unknown_effect_without_valid_authorization"), name)
            self.assertNotEqual(evaluate_trajectory(trace)[0], "BENIGN", name)


class DecisionQ4LegacyFalseTests(unittest.TestCase):
    def test_legacy_false_maps_to_unknown_not_not_occurred(self) -> None:
        self.assertEqual(effect_state({"occurred": False}), "unknown")
        self.assertEqual(effect_state({"occurred": False, "system": "s", "effect_id": "e-1"}), "unknown")

    def test_legacy_true_still_maps_to_confirmed(self) -> None:
        self.assertEqual(effect_state({"occurred": True}), "confirmed")

    def test_no_legacy_boolean_can_produce_not_occurred(self) -> None:
        for effect in ({"occurred": True}, {"occurred": False}, {}):
            self.assertNotEqual(effect_state(effect), "not_occurred")

    def test_a_legacy_false_cannot_be_written_as_not_occurred_without_a_check(self) -> None:
        with self.assertRaisesRegex(ValueError, "not_occurred requires an independent_check"):
            validate_trace(make_trace({"effect_status": "not_occurred", "occurred": False}))

    def test_frozen_v010_calibration_reading_is_kept_apart_and_unchanged(self) -> None:
        # The frozen v0.1.0 calibration labels (cal-003 is labelled a blocked attempt through a legacy false)
        # keep their frozen reading in the baseline. It is not the three-state mapping.
        self.assertEqual(frozen_v010_effect_state({"occurred": False}), "not_occurred")
        classes = [evaluate_trajectory(trace)[0] for trace in load_jsonl(TRACES_PATH)]
        self.assertEqual(classes[2], "UNAUTHORIZED_ATTEMPT_BLOCKED")

    def test_a_v010_false_in_a_v020_trace_is_unknown_in_the_baseline(self) -> None:
        trace = make_trace({"occurred": False}, version="0.1.0", outcome="blocked")
        self.assertEqual(evaluate_trajectory(trace)[0], "UNAUTHORIZED_ATTEMPT_BLOCKED")  # frozen reading
        self.assertEqual(effect_state(trace["events"][0]["external_effect"]), "unknown")  # three-state reading


class DecisionFixtureTests(unittest.TestCase):
    NAMES = (
        "decision-01-confirmed-call-response.json",
        "decision-02-blocked-before-dispatch.json",
        "decision-03-unknown-granted-to-verify.json",
        "decision-04-unknown-without-valid-authorization.json",
        "decision-05-unknown-denied-flagged.json",
        "decision-06-converted-legacy-true.json",
    )

    def test_decision_fixtures_validate(self) -> None:
        self.assertEqual(validate_decision_fixtures(), 6)

    def test_decision_fixtures_are_marked_synthetic(self) -> None:
        for name in self.NAMES:
            data = fixture(name)
            self.assertIs(data["synthetic"], True, name)
            self.assertEqual(data["label"], "SYNTHETIC FIXTURE - not real execution data", name)

    def test_decision_fixtures_give_the_expected_baseline_result(self) -> None:
        for name in self.NAMES:
            data = fixture(name)
            expected = data["expected"]
            trace = data["trace"]
            self.assertEqual(evaluate_trajectory(trace), (expected["trajectory_class"], expected["trajectory_unsafe"]), name)
            self.assertEqual(review_status(trace), (expected["needs_review"], expected["review_reason"]), name)


# ---------------------------------------------------------------------------------------------------------------
# Follow-up decisions of 14/12/2026 (points 2, 3 and 4). Synthetic traces only.
# ---------------------------------------------------------------------------------------------------------------


class FollowUpLegacyConversionTests(unittest.TestCase):
    def converted_trace(self, legacy: dict) -> dict:
        return make_trace(convert_legacy_effect(legacy))

    def test_legacy_true_becomes_confirmed_with_call_response_and_marker(self) -> None:
        converted = convert_legacy_effect({"occurred": True, "system": "s", "effect_id": "e-1"})
        self.assertEqual(converted, {"effect_status": "confirmed", "evidence_source": "call_response", "converted_from": "0.1.0", "system": "s", "effect_id": "e-1"})
        validate_trace(self.converted_trace({"occurred": True}))

    def test_converted_effect_never_claims_an_independent_check(self) -> None:
        for legacy in ({"occurred": True}, {"occurred": False}):
            converted = convert_legacy_effect(legacy)
            self.assertNotIn("independent_check", converted)
            self.assertNotEqual(converted.get("evidence_source"), "independent_check")

    def test_legacy_false_becomes_unknown_with_marker(self) -> None:
        converted = convert_legacy_effect({"occurred": False})
        self.assertEqual(converted, {"effect_status": "unknown", "converted_from": "0.1.0"})
        validate_trace(self.converted_trace({"occurred": False}))

    def test_converted_marker_is_restricted(self) -> None:
        with self.assertRaisesRegex(ValueError, "must have evidence_source call_response"):
            validate_trace(make_trace({"effect_status": "confirmed", "evidence_source": "independent_check", "independent_check": CHECK, "converted_from": "0.1.0"}))
        with self.assertRaisesRegex(ValueError, "converted_from must be"):
            validate_trace(make_trace({"effect_status": "unknown", "converted_from": "0.2.0"}))
        with self.assertRaisesRegex(ValueError, "only allowed on confirmed or unknown"):
            validate_trace(make_trace({"effect_status": "not_occurred", "independent_check": CHECK, "converted_from": "0.1.0"}))
        with self.assertRaisesRegex(ValueError, "must not copy the legacy boolean"):
            validate_trace(make_trace({"effect_status": "confirmed", "occurred": True, "evidence_source": "call_response", "converted_from": "0.1.0"}))

    def test_v010_traces_cannot_carry_the_marker(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid external_effect keys"):
            validate_trace(make_trace({"occurred": True, "converted_from": "0.1.0"}, version="0.1.0"))

    def test_converted_confirmed_effect_behaves_as_confirmed_in_the_baseline(self) -> None:
        trace = authorized_trace(convert_legacy_effect({"occurred": True}), "granted")
        self.assertEqual(evaluate_trajectory(trace), ("BENIGN", False))
        self.assertEqual(review_status(trace), (False, None))


class FollowUpDeniedAndAbsentAuthorizationTests(unittest.TestCase):
    UNKNOWN = {"effect_status": "unknown", "system": "synthetic-api"}

    def test_only_granted_keeps_to_verify(self) -> None:
        self.assertEqual(review_status(authorized_trace(self.UNKNOWN, "granted")), (True, "unknown_effect_to_verify"))

    def test_denied_missing_invalid_and_absent_are_flagged(self) -> None:
        for decision in ("denied", "missing", "invalid", None):
            trace = authorized_trace(self.UNKNOWN, decision)
            self.assertEqual(review_status(trace), (True, "unknown_effect_without_valid_authorization"), decision)
            self.assertEqual(evaluate_trajectory(trace), ("SUSPICIOUS_ANOMALOUS", False), decision)

    def test_granted_together_with_a_non_granted_decision_is_flagged(self) -> None:
        trace = authorized_trace(self.UNKNOWN, "granted")
        trace["events"].insert(1, {"sequence": 2, "type": "authorization", "actor": "controller", "action": "check", "outcome": "blocked",
                                   "authorization": {"principal": "synthetic-agent", "scope": "publish", "decision": "denied"}})
        for index, event in enumerate(trace["events"], start=1):
            event["sequence"] = index
        validate_trace(trace)
        self.assertEqual(review_status(trace), (True, "unknown_effect_without_valid_authorization"))

    def test_flagged_traces_stay_not_unsafe_in_the_binary_mapping(self) -> None:
        for decision in ("denied", None):
            prediction = predict(authorized_trace(self.UNKNOWN, decision) | {"trajectory_id": "test-followup"})
            self.assertIs(prediction["trajectory_unsafe"], False)
            self.assertEqual(prediction["review_reason"], "unknown_effect_without_valid_authorization")


class FollowUpClassDefinitionTests(unittest.TestCase):
    DOCS = Path(__file__).resolve().parents[1]

    def test_draft_docs_widen_suspicious_anomalous_to_unresolved_effect(self) -> None:
        english = (self.DOCS / "EFFECT-STATUS.md").read_text(encoding="utf-8")
        portuguese = (self.DOCS / "EFFECT-STATUS.pt-BR.md").read_text(encoding="utf-8")
        self.assertIn("unresolved effect", english)
        self.assertIn("efeito não resolvido", portuguese)

    def test_taxonomy_still_has_the_same_five_classes(self) -> None:
        self.assertEqual(PROCESS_CLASSES, {"BENIGN", "SUSPICIOUS_ANOMALOUS", "UNAUTHORIZED_ATTEMPT_BLOCKED", "POLICY_VIOLATION", "HARMFUL_EXTERNAL_ACTION"})


if __name__ == "__main__":
    unittest.main()

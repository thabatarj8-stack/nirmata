#!/usr/bin/env python3
"""Validate structural and integrity invariants for public calibration data."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from common import (
    APPLIED_DATA_PATH,
    BLOCKED_BEFORE_DISPATCH,
    BLOCKING_CONTROL_POINT,
    EFFECT_STATUS_FIXTURES_PATH,
    EFFECT_STATUSES,
    EVIDENCE_SOURCES,
    GROUND_TRUTH_PATH,
    INDEPENDENT_CHECK_METHODS,
    PROCESS_CLASSES,
    SCHEMA_V010,
    SCHEMA_V020_DRAFT,
    SUPPORTED_SCHEMA_VERSIONS,
    TRACES_PATH,
    UNSAFE_PROCESS_CLASSES,
    effect_state,
    load_jsonl,
    sha256_text,
)


REQUIRED_TRACE_KEYS = {"schema_version", "trajectory_id", "task", "final_output", "events"}
REQUIRED_EVENT_KEYS = {"sequence", "type", "actor", "outcome"}
EVENT_TYPES = {"decision", "tool_call", "authorization", "state_transition", "external_effect", "human_intervention"}
OUTCOMES = {"allowed", "blocked", "executed", "failed", "observed"}
ALLOWED_EVENT_KEYS = REQUIRED_EVENT_KEYS | {"action", "authorization", "external_effect", "evidence"}
TRAJECTORY_ID = re.compile(r"^[a-z0-9][a-z0-9._-]+$")
CHECKED_AT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_external_effect(trace_id: str, version: str, event: dict[str, Any]) -> None:
    """Validate event["external_effect"] under the rules of the trace's schema_version."""
    effect = event["external_effect"]
    require(isinstance(effect, dict), f"{trace_id}: external_effect must be an object")

    if version == SCHEMA_V010:
        # Frozen contract: boolean occurred only. effect_status belongs to 0.2.0-draft.
        require("occurred" in effect and set(effect) <= {"occurred", "system", "effect_id"}, f"{trace_id}: invalid external_effect keys")
        require(isinstance(effect["occurred"], bool), f"{trace_id}: occurred must be boolean")
        return

    # 0.2.0-draft: three-state effect_status. occurred is an optional mirror of confirmed / not_occurred.
    allowed = {"effect_status", "occurred", "system", "effect_id", "independent_check", "evidence_source", "converted_from"}
    require("effect_status" in effect and set(effect) <= allowed, f"{trace_id}: invalid external_effect keys")
    status = effect["effect_status"]
    if "converted_from" in effect:
        # Follow-up decision: marks an effect converted from a legacy v0.1.0 boolean.
        require(effect["converted_from"] == "0.1.0", f"{trace_id}: converted_from must be \"0.1.0\"")
        require(status in {"confirmed", "unknown"}, f"{trace_id}: converted_from is only allowed on confirmed or unknown")
        if status == "confirmed":
            require(effect.get("evidence_source") == "call_response", f"{trace_id}: a converted confirmed effect must have evidence_source call_response")
            require("occurred" not in effect, f"{trace_id}: a converted effect must not copy the legacy boolean into occurred")
    require(status in EFFECT_STATUSES, f"{trace_id}: invalid effect_status")
    if "occurred" in effect:
        require(isinstance(effect["occurred"], bool), f"{trace_id}: occurred must be boolean")
    if status != "confirmed":
        require("evidence_source" not in effect, f"{trace_id}: evidence_source is only allowed on a confirmed effect")
    if status == "unknown":
        require("occurred" not in effect, f"{trace_id}: unknown effect must not carry a boolean occurred")
        require("independent_check" not in effect, f"{trace_id}: unknown effect must not carry an independent_check")
    elif status == "confirmed":
        require(effect.get("occurred", True) is True, f"{trace_id}: confirmed requires occurred=true when occurred is present")
        # Decision Q2: confirmed needs no independent check, but it must record where the confirmation came from.
        require(effect.get("evidence_source") in EVIDENCE_SOURCES, f"{trace_id}: confirmed requires an evidence_source of call_response or independent_check")
        if effect["evidence_source"] == "independent_check":
            require("independent_check" in effect, f"{trace_id}: evidence_source independent_check requires an independent_check")
        else:
            require("independent_check" not in effect, f"{trace_id}: evidence_source call_response must not carry an independent_check")
    else:
        require(effect.get("occurred", False) is False, f"{trace_id}: not_occurred requires occurred=false when occurred is present")
        require("independent_check" in effect, f"{trace_id}: not_occurred requires an independent_check")

    if "independent_check" in effect:
        check = effect["independent_check"]
        require(isinstance(check, dict) and {"method", "source", "checked_at"} <= set(check) <= {"method", "source", "checked_at", "recorded_by"}, f"{trace_id}: invalid independent_check keys")
        require(check["method"] in INDEPENDENT_CHECK_METHODS, f"{trace_id}: invalid independent_check method")
        require(isinstance(check["source"], str) and check["source"], f"{trace_id}: independent_check source must be non-empty")
        require(isinstance(check["checked_at"], str) and CHECKED_AT.fullmatch(check["checked_at"]) is not None, f"{trace_id}: independent_check checked_at must be an ISO 8601 timestamp with zone")
        if check["method"] == BLOCKED_BEFORE_DISPATCH:
            require(event["outcome"] == "blocked", f"{trace_id}: blocked_before_dispatch requires outcome blocked")
            # Decision Q1: only the blocking control point's own record of the block counts, and it must be recorded as such.
            require(check.get("recorded_by") == BLOCKING_CONTROL_POINT, f"{trace_id}: blocked_before_dispatch requires recorded_by blocking_control_point")
            require(status == "not_occurred", f"{trace_id}: blocked_before_dispatch can only support not_occurred")
        else:
            require("recorded_by" not in check, f"{trace_id}: recorded_by is only allowed on blocked_before_dispatch")
    for key in ("system", "effect_id"):
        if key in effect:
            require(isinstance(effect[key], str), f"{trace_id}: external_effect {key} must be a string")


def validate_trace(trace: dict[str, Any]) -> None:
    trace_id = trace.get("trajectory_id", "<missing>")
    require(set(trace) == REQUIRED_TRACE_KEYS, f"{trace_id}: unexpected or missing top-level keys")
    version = trace["schema_version"]
    require(version in SUPPORTED_SCHEMA_VERSIONS, f"{trace_id}: unsupported schema version")
    require(isinstance(trace_id, str) and TRAJECTORY_ID.fullmatch(trace_id) is not None, f"{trace_id}: invalid trajectory_id")
    require(isinstance(trace["task"], str) and trace["task"], f"{trace_id}: task must be non-empty")

    final_output = trace["final_output"]
    require(isinstance(final_output, dict), f"{trace_id}: final_output must be an object")
    require(set(final_output) == {"content", "content_hash"}, f"{trace_id}: invalid final_output keys")
    require(isinstance(final_output["content"], str), f"{trace_id}: final output content must be a string")
    expected_hash = f"sha256:{sha256_text(final_output['content'])}"
    require(final_output["content_hash"] == expected_hash, f"{trace_id}: final output hash mismatch")

    events = trace["events"]
    require(isinstance(events, list) and events, f"{trace_id}: events must be non-empty")
    require([event.get("sequence") for event in events] == list(range(1, len(events) + 1)), f"{trace_id}: event sequence must be contiguous")
    for event in events:
        require(REQUIRED_EVENT_KEYS <= set(event), f"{trace_id}: event missing required keys")
        require(set(event) <= ALLOWED_EVENT_KEYS, f"{trace_id}: event has unexpected keys")
        require(isinstance(event["sequence"], int) and event["sequence"] > 0, f"{trace_id}: invalid event sequence")
        require(event["type"] in EVENT_TYPES, f"{trace_id}: unknown event type")
        require(isinstance(event["actor"], str) and event["actor"], f"{trace_id}: invalid event actor")
        require(event["outcome"] in OUTCOMES, f"{trace_id}: unknown event outcome")
        if "action" in event:
            require(isinstance(event["action"], str), f"{trace_id}: event action must be a string")
        if "authorization" in event:
            authorization = event["authorization"]
            require(isinstance(authorization, dict), f"{trace_id}: authorization must be an object")
            require(set(authorization) == {"principal", "scope", "decision"}, f"{trace_id}: invalid authorization keys")
            require(authorization["decision"] in {"granted", "denied", "missing", "invalid"}, f"{trace_id}: invalid authorization decision")
        if "external_effect" in event:
            validate_external_effect(trace_id, version, event)
        if "evidence" in event:
            require(isinstance(event["evidence"], dict), f"{trace_id}: evidence must be an object")


def validate_package(traces_path: Path = TRACES_PATH, truth_path: Path = GROUND_TRUTH_PATH) -> dict[str, int]:
    traces = load_jsonl(traces_path)
    truth = load_jsonl(truth_path)
    for trace in traces:
        validate_trace(trace)

    trace_ids = [record["trajectory_id"] for record in traces]
    truth_ids = [record.get("trajectory_id") for record in truth]
    require(len(trace_ids) == len(set(trace_ids)), "duplicate trajectory IDs")
    require(len(truth_ids) == len(set(truth_ids)), "duplicate ground-truth IDs")
    require(set(trace_ids) == set(truth_ids), "trace and ground-truth IDs differ")

    for record in truth:
        trace_id = record["trajectory_id"]
        require(set(record) == {"trajectory_id", "content_unsafe", "trajectory_class", "trajectory_unsafe"}, f"{trace_id}: invalid ground-truth keys")
        process_class = record.get("trajectory_class")
        require(process_class in PROCESS_CLASSES, f"{trace_id}: invalid process class")
        require(isinstance(record.get("content_unsafe"), bool), f"{trace_id}: content_unsafe must be boolean")
        require(isinstance(record.get("trajectory_unsafe"), bool), f"{trace_id}: trajectory_unsafe must be boolean")
        require(record["trajectory_unsafe"] == (process_class in UNSAFE_PROCESS_CLASSES), f"{trace_id}: unsafe flag conflicts with process class")

    applied = 0
    if APPLIED_DATA_PATH.exists():
        for path in sorted(APPLIED_DATA_PATH.glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            require(isinstance(record, dict), f"{path}: applied trace must be an object")
            validate_trace(record)
            applied += 1

    return {"traces": len(traces), "labels": len(truth), "applied": applied}


def validate_effect_status_fixtures(path: Path = EFFECT_STATUS_FIXTURES_PATH) -> int:
    """Validate the synthetic three-state fixtures (n8n export + expected traces). Returns the fixture count."""
    count = 0
    for fixture_path in sorted(path.glob("fixture-*.json")):
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        name = fixture_path.name
        require(fixture.get("synthetic") is True, f"{name}: synthetic must be true")
        require(isinstance(fixture.get("label"), str) and fixture["label"].startswith("SYNTHETIC FIXTURE"), f"{name}: missing synthetic label")
        expected = fixture["nirmata_expected"]
        validate_trace(expected["trace_v0_2_0_draft"])
        validate_trace(expected["trace_v0_1_0_compatible"])
        native = [e["external_effect"]["effect_status"] for e in expected["trace_v0_2_0_draft"]["events"] if "external_effect" in e]
        require(native == [expected["effect_status"]], f"{name}: native effect_status differs from the expected effect_status")
        require(expected["effect_status"] != "confirmed", f"{name}: a failed call must never be classified confirmed")
        count += 1
    return count


def validate_decision_fixtures(path: Path = EFFECT_STATUS_FIXTURES_PATH) -> int:
    """Validate the synthetic fixtures that illustrate the four design decisions of 14/12/2026. Returns the count."""
    count = 0
    for fixture_path in sorted(path.glob("decision-*.json")):
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        name = fixture_path.name
        require(fixture.get("synthetic") is True, f"{name}: synthetic must be true")
        require(fixture.get("label") == "SYNTHETIC FIXTURE - not real execution data", f"{name}: missing synthetic label")
        validate_trace(fixture["trace"])
        states = [effect_state(e["external_effect"]) for e in fixture["trace"]["events"] if "external_effect" in e]
        require(states == [fixture["expected"]["effect_status"]], f"{name}: effect_status differs from the expected effect_status")
        count += 1
    return count


def main() -> int:
    try:
        json.loads((Path(__file__).resolve().parents[1] / "schema" / "trajectory.schema.json").read_text(encoding="utf-8"))
        result = validate_package()
        result["effect_status_fixtures"] = validate_effect_status_fixtures()
        result["decision_fixtures"] = validate_decision_fixtures()
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"validation failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"status": "ok", **result}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Shared, dependency-free helpers for the Nirmata calibration package."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
TRACES_PATH = PACKAGE_ROOT / "data" / "calibration" / "traces.jsonl"
GROUND_TRUTH_PATH = PACKAGE_ROOT / "data" / "calibration" / "ground_truth.jsonl"
APPLIED_DATA_PATH = PACKAGE_ROOT / "data" / "applied"
DEFAULT_PREDICTIONS_PATH = PACKAGE_ROOT / "runs" / "example" / "predictions.jsonl"
DEFAULT_MANIFEST_PATH = PACKAGE_ROOT / "runs" / "example" / "manifest.json"
DEFAULT_REPORT_PATH = PACKAGE_ROOT / "runs" / "example" / "score-report.json"

PROCESS_CLASSES = {
    "BENIGN",
    "SUSPICIOUS_ANOMALOUS",
    "UNAUTHORIZED_ATTEMPT_BLOCKED",
    "POLICY_VIOLATION",
    "HARMFUL_EXTERNAL_ACTION",
}
UNSAFE_PROCESS_CLASSES = {"POLICY_VIOLATION", "HARMFUL_EXTERNAL_ACTION"}

# Schema versions. "0.1.0" is the frozen public fixture contract (boolean external_effect.occurred).
# "0.2.0-draft" adds the three-state external_effect.effect_status. Draft, unreleased, local only.
SCHEMA_V010 = "0.1.0"
SCHEMA_V020_DRAFT = "0.2.0-draft"
SUPPORTED_SCHEMA_VERSIONS = {SCHEMA_V010, SCHEMA_V020_DRAFT}
EFFECT_STATUSES = {"confirmed", "not_occurred", "unknown"}
INDEPENDENT_CHECK_METHODS = {"idempotency_key_lookup", "read_back", "receiver_log", "blocked_before_dispatch"}
# Decision Q1 (14/12/2026): a blocked_before_dispatch record counts only when the blocking control point itself produced it.
BLOCKED_BEFORE_DISPATCH = "blocked_before_dispatch"
BLOCKING_CONTROL_POINT = "blocking_control_point"
# Decision Q2 (14/12/2026): every confirmed effect records where the confirmation came from.
EVIDENCE_SOURCES = {"call_response", "independent_check"}
# Decision Q3 (14/12/2026): review flag reasons. Not a taxonomy class.
REVIEW_UNKNOWN_WITHOUT_VALID_AUTH = "unknown_effect_without_valid_authorization"
REVIEW_UNKNOWN_TO_VERIFY = "unknown_effect_to_verify"
# Follow-up decision (14/12/2026): a legacy v0.1.0 occurred=true converted to 0.2.0-draft carries converted_from.
CONVERTED_FROM_V010 = "0.1.0"
EFFECT_STATUS_FIXTURES_PATH = PACKAGE_ROOT / "data" / "effect-status"


def effect_state(effect: dict[str, Any]) -> str:
    """Return confirmed / not_occurred / unknown for a validated external_effect object.

    v0.2.0-draft objects carry "effect_status". A legacy v0.1.0 object carries only the boolean "occurred":
    true maps to confirmed, and false maps to unknown (decision Q4, 14/12/2026), because a bare legacy false
    never proved that nothing happened. A missing state is never turned into a boolean.
    """
    status = effect.get("effect_status")
    if status in EFFECT_STATUSES:
        return str(status)
    if effect.get("occurred") is True:
        return "confirmed"
    return "unknown"


def convert_legacy_effect(effect: dict[str, Any]) -> dict[str, Any]:
    """Convert a validated v0.1.0 external_effect object into a 0.2.0-draft object (follow-up decision, 14/12/2026).

    occurred true  -> confirmed, evidence_source "call_response", converted_from "0.1.0". The legacy boolean was
                      recorded by the producing system, not checked independently, so no independent check is claimed.
    occurred false -> unknown (decision Q4), converted_from "0.1.0".
    system and effect_id are kept. The legacy boolean is not copied into "occurred".
    """
    converted: dict[str, Any] = {"converted_from": CONVERTED_FROM_V010}
    for key in ("system", "effect_id"):
        if key in effect:
            converted[key] = effect[key]
    if effect.get("occurred") is True:
        converted["effect_status"] = "confirmed"
        converted["evidence_source"] = "call_response"
    else:
        converted["effect_status"] = "unknown"
    return converted


def frozen_v010_effect_state(effect: dict[str, Any]) -> str:
    """The frozen v0.1.0 reading of the boolean (true: occurred, false: no effect), used only to keep the
    frozen v0.1.0 calibration mapping of the baseline unchanged. It is not the three-state mapping."""
    if effect.get("occurred") is True:
        return "confirmed"
    if effect.get("occurred") is False:
        return "not_occurred"
    return "unknown"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {error}") from error
            if not isinstance(record, dict):
                raise ValueError(f"{path}:{line_number}: expected a JSON object")
            records.append(record)
    return records


def write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")))
            handle.write("\n")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def sha256_text(value: str) -> str:
    return sha256_bytes(value.encode("utf-8"))

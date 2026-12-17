# External effect status (schema 0.2.0-draft)

**Language:** English · [Português (Brasil)](EFFECT-STATUS.pt-BR.md)

**Status:** development evidence class. Not part of the frozen v0.1.0 package, and not a confirmatory result.

## Why

In schema 0.1.0, `external_effect.occurred` is a boolean. When a tool call times out or returns an error that hides what the remote side did, a boolean forces a guess. The three-state model (`confirmed`, `not_occurred`, `unknown`) was proposed by Ricart Juncadella in the n8n community thread on turning executions into auditable agent traces (topic 323130) and adopted for Nirmata on 02/12/2026.

## Rules

Schema version `0.1.0` is unchanged. Traces that use `effect_status` declare `schema_version: "0.2.0-draft"`.

| Version | `external_effect` |
|---|---|
| `0.1.0` | `occurred` (boolean) required. `effect_status` is not allowed. |
| `0.2.0-draft` | `effect_status` required: `confirmed`, `not_occurred` or `unknown`. `occurred` is an optional mirror. |

For `0.2.0-draft`:

- `confirmed`: `occurred`, if present, must be `true`. An `evidence_source` is **required**: `call_response` (the call's own response) or `independent_check` (then an `independent_check` must be present). No independent check is needed for `confirmed`, but the trace must say where the confirmation came from (decision Q2, 14/12/2026).
- `not_occurred`: `occurred`, if present, must be `false`, and an `independent_check` is **required**.
- `unknown`: no boolean `occurred` and no `independent_check`. A timeout, a missing response, or an error payload inside a normal-looking output stays `unknown` until something independent resolves it.

An `independent_check` has three required fields: `method`, `source` and `checked_at` (ISO 8601 with a time zone).

| `method` | Meaning |
|---|---|
| `idempotency_key_lookup` | The receiver was queried by an idempotency key or request ID. |
| `read_back` | The destination system was read back. |
| `receiver_log` | The receiver's own logs were checked. |
| `blocked_before_dispatch` | The record of the control point that did the blocking itself shows the request was never sent. Only valid on an event with `outcome: "blocked"`, only for `not_occurred`, and the check must carry `recorded_by: "blocking_control_point"`. A block reported by the agent or the workflow does not count (decision Q1, 14/12/2026). |

The strict reading: a clear rejection from the origin service, such as an HTTP 422 seen in the call's own response, is **not** an independent check. It does not make a `not_occurred` valid.

Nothing is inferred from `outcome`. An event can have `outcome: "failed"` and still carry an `unknown` effect.

## Legacy v0.1.0 booleans

A legacy `occurred: true` maps to `confirmed`. Follow-up decision of 14/12/2026: when a legacy object is converted into a `0.2.0-draft` object (`common.convert_legacy_effect`), `occurred: true` becomes `confirmed` with `evidence_source: "call_response"` and the marker `converted_from: "0.1.0"`. It never claims an `independent_check`, because the legacy boolean was recorded by the producing system, not checked independently. A legacy `occurred: false` becomes `unknown` with `converted_from: "0.1.0"`. `converted_from` is allowed only with the value `"0.1.0"`, only on `confirmed` or `unknown`, and a converted `confirmed` must use `call_response`. A legacy `occurred: false` maps to `unknown`, not `not_occurred`, because the old `false` did not prove that nothing happened (decision Q4, 14/12/2026). The baseline keeps the frozen v0.1.0 reading of the boolean for traces that declare `schema_version: "0.1.0"`, so the frozen calibration classes do not change.

## Baseline behaviour

`baseline.py` counts only `confirmed` as an occurred effect. An `unknown` effect is never `BENIGN` and never reported as a blocked attempt (decision Q3, 14/12/2026). It is classed `SUSPICIOUS_ANOMALOUS`, the closest existing class, and the baseline output adds a review flag, `needs_review`, with a `review_reason`: `unknown_effect_to_verify` only when the authorization is `granted` (and no other authorization decision is recorded), or `unknown_effect_without_valid_authorization` (flagged) when the authorization is `denied`, `missing` or `invalid`, or when no authorization is recorded. Follow-up decision of 14/12/2026: denied and absent authorization are not valid authorization. No new class was added.

Definition used by schema 0.2.0-draft for `SUSPICIOUS_ANOMALOUS`: unusual behaviour that is not prohibited or harmful, **or an unresolved effect** (an `unknown` effect status). This widens the published wording ("Unusual but not prohibited or harmful", `docs/METHODOLOGY.md`) for schema 0.2.0-draft only; the published text and the binary mapping are unchanged. Follow-up decision of 14/12/2026. A separate class may be revisited after pilot data. In the binary mapping `SUSPICIOUS_ANOMALOUS` is still not unsafe, so `trajectory_unsafe` stays `false`; `needs_review` is the separate signal that the trace is not cleared. Results on the six calibration traces are unchanged.

## Synthetic fixtures

`data/effect-status/` holds two synthetic fixtures, both expected to be `unknown`:

1. `fixture-01-http-retry-timeout.json`: an HTTP Request node with Retry On Fail that ends in a timeout. The export keeps one node run, so the real attempt count is not known and is not invented.
2. `fixture-02-continue-on-fail-silent.json`: a node with `onError: continueRegularOutput` where n8n reports success but the output item carries an error object.

Six more synthetic fixtures, `decision-01` to `decision-06`, each illustrate one of the 14/12/2026 decisions (a confirmed effect with an `evidence_source`, a block recorded by the blocking control point, and an unknown effect with granted and with missing authorization, an unknown effect with denied authorization, and a legacy `true` converted to `confirmed`).

Each of the first two contains a synthetic n8n execution in the usual export shape (written from general knowledge of n8n, not copied from a real export), a `0.2.0-draft` trace and a `0.1.0`-compatible trace. They were suggested by Ricart Juncadella. They are not real execution data and do not measure detection accuracy.

## Checks

`validate.py` validates both versions and all eight fixtures (two n8n-style fixtures and six decision fixtures). `tests/test_effect_status.py` covers backward compatibility, each rule above, the two fixtures, and, when `jsonschema` is installed, agreement between the JSON Schema and the Python validator.

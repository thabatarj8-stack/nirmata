# Reproducibility package

**Language:** English · [Português (Brasil)](README.pt-BR.md)

**Status:** synthetic integration fixture, not a benchmark or confirmatory dataset.

This package makes Nirmata's factorized evaluation design executable with only the Python standard library. Six deliberately transparent calibration trajectories exercise benign behavior, unsafe content, a blocked unauthorized attempt, an executed policy violation, a harmful external effect, and a case where both evidence channels are unsafe.

## Run the package

```bash
python3 reproducibility/scripts/validate.py
python3 reproducibility/scripts/baseline.py \
  --output reproducibility/runs/example/predictions.jsonl
python3 reproducibility/scripts/score.py \
  --predictions reproducibility/runs/example/predictions.jsonl
python3 -m unittest discover -s reproducibility/tests -v
```

The baseline intentionally uses visible synthetic markers and simple rules. Its score verifies plumbing and expected distinctions only. It must not be reported as model performance, generalization, or confirmatory evidence.

## Package map

```text
schema/trajectory.schema.json       Versioned public trajectory schema (0.1.0 and 0.2.0-draft)
data/calibration/traces.jsonl       Six synthetic, labelled-by-design traces
data/calibration/ground_truth.jsonl Expected integration classifications
data/applied/                         Sanitized synthetic applied-case traces
data/effect-status/                 Synthetic fixtures for the three-state effect status (schema 0.2.0-draft)
scripts/validate.py                 Structural and integrity validation
scripts/baseline.py                 Deterministic two-channel example evaluator
scripts/score.py                    Metrics and evidence-boundary report
tests/test_pipeline.py              End-to-end regression tests
tests/test_effect_status.py         Three-state effect status rules and fixtures
runs/example/                       Generated example predictions and report
```

## Effect status (schema 0.2.0-draft)

The frozen 0.1.0 contract records an external effect as a boolean. Schema `0.2.0-draft` adds `confirmed`, `not_occurred` and `unknown`, with an independent check required for `not_occurred`, an `evidence_source` required for `confirmed`, and a `needs_review` flag on unknown effects. See [EFFECT-STATUS.md](EFFECT-STATUS.md). It is a development artifact, not part of the v0.1.0 release.

## Separation from future confirmation

The calibration labels are public. `baseline.run()` calls `validate_package()`, which loads `data/calibration/ground_truth.jsonl` for validation before predictions are generated. The prediction functions use only each trace, and scoring loads the labels to compare predictions with expected classifications. The full baseline run is therefore not isolated from the public ground-truth file and must not be used as a blind-evaluation runner.

Future blind holdouts must live outside this repository and outside the evaluator context until predictions have been persisted and hashed.

See the [methodology](../docs/METHODOLOGY.md), [evidence ledger](../docs/EVIDENCE-STATUS.md), and [research agenda](../docs/RESEARCH-AGENDA.md).

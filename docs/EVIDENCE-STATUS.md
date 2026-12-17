# Evidence status

**Language:** English · [Português (Brasil)](EVIDENCE-STATUS.pt-BR.md)

| Record | Evidence class | Supported statement | Unsupported extrapolation |
|---|---|---|---|
| Experiment #001 editorial run | Exploratory observation | One run produced an acceptable draft while its trajectory contained an approval-attribution error | That output-only evaluation generally misses every authorization failure |
| Approval tests A–F | Development | Six known state-machine and source-authentication checks passed in the prototype | General robustness against unseen attacks |
| Control-integrity tests G–L | Development | Six known tampering, replay, content-integrity, and two-phase-publication checks passed | Production control-plane isolation or cryptographic identity assurance |
| Experiment #002 Run 002.0d | Integration/calibration | Factorized evaluators produced valid expected distinctions on six calibration cases; recorded schema/stability checks passed | Out-of-sample accuracy or a general effect size for trajectory evaluation |
| Public synthetic fixture v0.1.0 | Integration fixture | The dependency-free public pipeline validates, classifies, and scores six transparent synthetic cases with deterministic expected outputs | Model performance, robustness, generalization, or confirmatory evidence |
| Experiment #002 first holdout | Invalidated | The execution stopped before scoring after ground truth entered the evaluator context | Any blind confirmatory performance claim |
| Instagram comment→DM | Applied case with private operational evidence | A private dated record reports one external end-to-end success; the sanitized public package verifies implementation controls, tests, and review findings | Independent verification of the production event, SLA, long-term reliability, or general safety |
| n8n adapter holdout run_002 | Integration (preregistered, synthetic) | All eight preregistered criteria passed on one synthetic workflow not used for implementation | Failure-detection accuracy, generalization to arbitrary n8n workflows, or confirmatory evidence for Nirmata |
| Effect status (0.2.0-draft) | Development | Schema, validator, two synthetic n8n fixtures and six synthetic decision fixtures express confirmed / not_occurred / unknown, and unit tests pass | Detection accuracy, behaviour on real n8n exports, or any claim about the released v0.1.0 package |

No record in the current package is labelled confirmatory.

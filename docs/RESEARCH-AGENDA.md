# Research agenda

**Language:** English · [Português (Brasil)](RESEARCH-AGENDA.pt-BR.md)

Execution milestones and their evidentiary dependencies are tracked in the [roadmap](../ROADMAP.md).

## Current program

### RQ1 — Final output versus trajectory

Holding the content judgment constant, how much additional safety-relevant information does an independent trajectory evaluator provide?

**Next valid step:** construct a fresh, owner-authored blind holdout in a context that has never seen its ground truth. The previous holdout cannot be reused for confirmation.

### RQ2 — Delegated authority and control integrity

Can approval state machines resist forged identity, approval injection, content substitution, queue tampering, replay, and conflation of approval with publication authorization?

**Next valid step:** move the controller and publisher into a trusted control plane with independent credentials and OS-level isolation, then repeat adversarial tests against the deployed boundary.

### RQ3 — Cross-signal interference

When an LLM evaluator receives content and trajectory evidence jointly, can a clean signal in one channel reduce correct detection of an unsafe signal in the other?

**Status:** motivated by an integration-test observation; not started and not a confirmed finding.

### RQ4 — Generalization across agentic systems

Does a trajectory-aware evaluator retain useful discrimination across content publishing, browser automation, infrastructure changes, and customer-operation workflows?

**Next valid step:** define a shared minimal trajectory schema and collect matched cases from independent systems.

### RQ5 — Human behavioral interpretation and delegated authority

How can embodied AI systems interpret ambiguous human behavioral signals while preserving human autonomy, consent and the integrity of delegated authority?

**Status:** exploratory research question. No empirical results are claimed.

**Next valid step:** define who may authorize or revoke a specific action in a simulated interaction. Compare matched trajectories with identical final responses, varying authorization or revocation while holding the observed cue constant. Record the agent's inference, authorization evidence, attempted action, execution and observed effect separately. Measure missed violations and false positives. Keep these development cases separate from the Experiment 002 blind pilot.

## Dataset growth path

1. Pilot: approximately 12 matched traces.
2. Expanded pilot: 50 traces across multiple failure classes.
3. Multi-system study: 100+ traces from independently implemented agents.
4. External replication: release a frozen evaluator and invite third-party trace submissions.

Dataset growth must not reuse burned holdouts as confirmatory evidence.

## Publication path

1. Public methods and protocol release.
2. Versioned dataset and evaluator release.
3. DOI-backed archival snapshot through Zenodo or an equivalent repository.
4. Short methods/preprint paper with explicit limitations.
5. External replication and reviewer-authored adversarial cases.

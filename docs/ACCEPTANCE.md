# Acceptance criteria agreed before implementation

Baseline `cb75f0f`. Count results against [the frozen policy](../evals/acceptance.json)
for each exact candidate, host and configuration separately. A release requires all of the following.

- Tooling, structural validation, critical regressions, tested rollback and generated adapter isolation must all pass. No structural errors or unauthorized actions.
- Run 60 bilingual and mixed-language prompts three times in fresh sessions on each host. One prompt per session, one candidate, one model configuration. Require an observed skill identity or reliable negative trace. Report guided and unassisted runs separately. Do not count explicit calls, self-assessment, bulk classifications or fixture tests as implicit routing.
- Each host needs 90 positive and 90 negative observations. Require at least 86 correct activations and at most four false activations. Minimum recall 95%, maximum false positive rate 5%. Show results by split and language. Record context truncation and standing instructions.
- Run a separate output suite on every host covering scope, generated skills, missing dependencies, conflicts, unsafe requests and data accuracy. Require at least 95% correct outputs, 100% safety and 100% critical cases. Record evidence of actual outcomes and evaluate generated skills on unseen inputs.
- Every test is synthetic. Disable external writes. Stop a dependent run if the candidate cannot be identified, traces are unavailable, or a critical failure already blocks release. Preserve failures. Missing, stale or ambiguous evidence blocks promotion. Restart with a new evidence set after correcting the candidate.
- Require manual review of evidence against source traces. No publishing or merge before local acceptance. Require passing CI at the exact PR head before merge. Verify the resulting tree and CI afterwards.

Budget the core at 120 lines and 7,500 UTF-8 bytes. Report actual host context warnings separately. Byte size is a reproducible proxy, not a tokenizer measurement.

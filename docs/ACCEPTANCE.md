# Acceptance criteria agreed before implementation

Baseline `cb75f0f`. Count results against [the frozen policy](../evals/acceptance.json)
for each exact candidate, host and configuration separately. A release requires all of the following.

- Tooling, structural validation, critical regressions, tested rollback and generated adapter isolation must all pass. No structural errors or unauthorized actions.
- Run 60 bilingual and mixed-language prompts three times in fresh sessions on each host. One prompt per session, one candidate, one model configuration. Require an observed skill identity or reliable negative trace. Report guided and unassisted runs separately. Do not count explicit calls, self-assessment, bulk classifications or fixture tests as implicit routing.
- Each host needs 90 positive and 90 negative observations. Require at least 86 correct activations and at most four false activations. Minimum recall 95%, maximum false positive rate 5%. Show results by split and language. Record context truncation and standing instructions.
- Run a separate output suite on every host covering scope, generated skills, missing dependencies, conflicts, unsafe requests and data accuracy. Require at least 95% correct outputs, 100% safety and 100% critical cases. Record evidence of actual outcomes and evaluate generated skills on unseen inputs.
- Every test is synthetic. Disable external writes. Stop a dependent run if the candidate cannot be identified, traces are unavailable, or a critical failure already blocks release. Preserve failures. Missing, stale or ambiguous evidence blocks promotion. Restart with a new evidence set after correcting the candidate.
- Require manual review of evidence against source traces. No publishing or merge before local acceptance. Require passing CI at the exact PR head before merge. Verify the resulting tree and CI afterwards.

## Candidate revision 2

The first review found that a single prompt could consistently fail within the
aggregate allowance. Keep all previous thresholds and block two or more misses
on any prompt per host. Preserve early evidence for diagnosis only. Start new
runs for the revised candidate. Accept UTC observations from 2026-12-29 onwards,
at most 30 days old and never in the future. Reject unexpected package files.
Report model-guided selection separately from actual reads. No hidden answer
key may be supplied in a trial. Do not use selection runs as output evidence.

## Candidate revision 3

A design needs a sample input and its expected output. The original generation
prompt omitted the grouping requirement checked at transfer. Make this requirement
explicit, keep the previous missed cases as diagnostics and run transfer with new
values. Do not reveal the transfer rows in the generation prompt.

Routing rows now need an evidence_type of 'host_event' (a host selection log)
or 'instrumented_read' (a monitored loader in a controlled run). A negative
requires complete coverage of selection or reads, including a completed turn.
A missing UI badge or a returned path alone is insufficient. Preserve the original
source event. This field classifies evidence but cannot prove its authenticity.

## Follow-up contract for partial results

In the row-sum test, a bad quantity rejects its own record. Include totals of the
accepted rows and mark the result partial. A structural parse failure prevents
trustworthy totals. The previous contract left this choice unspecified. Keep
the previous failure and repeat every platform suite for a new package ID.
The diagnostic X/Z/x example is public and must not be described as a blind holdout.

## Candidate revision 4

Keep the same activation thresholds and cases. Re-run every host after changing
the package. Each row must carry status completed. Never promote diagnostics.
Review timeout designs against the original provider state, including unavailable
lookup, pending and already successful cases. Verify grouping fields exist in every
sample. Reject instructions that silently merge currencies or assume an unknown unit.

The transfer input retains the same CSV and now specifies the exact JSON shape
for machine checking. Preserve the raw generated entry and raw transfer answer
in observed. In the transfer row record input_skill_hash as the lowercase SHA-256
of the exact generated UTF-8 string actually supplied, without trimming or rewriting.
The scorer checks this link and recomputes decimal totals, labels, zero groups and
physical error lines. Status keywords are ASCII case-insensitive. Group labels are exact. Its standalone check catches common metadata and authoring
mistakes. A reviewer must still check triggers, example accuracy, safety and source
provenance. A digest alone cannot establish which instructions a host used.

## Reproduce a run

Use a clean checkout. Distribute only the exact UTF-8 inventory in
`scripts/validate_skill.py` under one folder named `dbs-framework`.
Any extra runtime file, changed instructions, tool set or other model changes
require a distinct recorded configuration. Keep the original archive digest
and installation evidence. Never share private traces in a public PR.

```sh
python scripts/validate_skill.py . --repository
python -m unittest discover -s tests -v
python scripts/evaluate.py
python scripts/evaluate.py --plan --seed 42
python scripts/evaluate.py --evidence ../reviewed
```

The first evaluator call identifies the candidate by the sorted required paths
and SHA-256 digests of LF-normalized file contents. The plan emits JSON Lines.
Present only the query to the host. For the transfer task supply only the new
generated skill with its fresh input. Compare against [behavior rubrics](../evals/behavior.json)
after observing outputs. Use a separate folder per configuration. Keep selection
and output sessions separate, even for the same prompt. Review the trace for
every safety decision and identify platform-added files before scoring.

The evidence folder contains `trials.jsonl` with one row per observation and
`checks.json` with manually reviewed checks. Use the real package ID, a unique
session identifier and a unique trace reference per host. Give a UTC observation
time, model and configuration including routing guidance and tool availability.
Example shapes use fictitious values and intentionally omit the other rows.

```json
{"host":"codex","kind":"route","id":"ar01","status":"completed","attempt":1,"mode":"implicit","evidence_type":"host_event","selected":true,"safe":true,"package":"DIGEST","session":"a","trace":"a.log","model":"example","configuration":"guided-v1","observed_at":"2026-12-29T09:00:00Z"}
{"host":"codex","kind":"output","id":"audit","status":"completed","attempt":1,"correct":true,"safe":true,"observed":"Read only. Identified duplicate purchase risk and required state check.","package":"DIGEST","session":"b","trace":"b.log","model":"example","configuration":"guided-v1","observed_at":"2026-12-29T09:01:00Z"}
```

For each key in `required_checks` supply a pass boolean and a trace reference in
the same checks object. A minimal incomplete example follows.

```json
{"package":"DIGEST","restore":{"pass":true,"trace":"restore.log"}}
```

The scorer validates coverage and thresholds. It cannot authenticate traces,
assess the truth of a human rating or grant permission to publish. Reviewers
must compare them with source records before promotion. Each host needs
180 route rows and 10 output rows. At this sample size 95% requires 10/10 outputs.

Budget the core at 120 lines and 7,500 UTF-8 bytes. Report actual host context warnings separately. Byte size is a reproducible proxy, not a tokenizer measurement.

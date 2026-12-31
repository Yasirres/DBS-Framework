# Support levels and acceptance

## Support for v1.1.0-beta.1

Codex, ChatGPT, Claude and Generic are **Experimental**. The beta did not
qualify for Verified or Guided. The [validation record](VALIDATION.md) explains
the limitations of the development trials. The optional Codex `AGENTS.md`
rule has not been tested in a native Codex session.

In the [policy](../evals/acceptance.json), `support` records the status of
this candidate. The scorer reports the outcome of an individual evaluation
in its own `support.codex` field. A pending evaluation leaves the beta's
declared support unchanged.

## Evaluation policy recorded before diagnosis · 2026-12-29

The [machine-readable policy](../evals/acceptance.json) replaces the previous
three-host release requirement. Only Codex is eligible for Verified or Guided.
ChatGPT, Claude and Generic are Experimental regardless of Codex results.
The model IDs in the policy are evaluation allowlists, not claims of service availability.
Authenticity is reviewed by a person against the original records.

1. Diagnose main at cb75f0f and 0ec42ba using the same 60 prompts from
   0ec42ba, once per version. Use fresh isolated Codex sessions with no account
   rule, the candidate plus only built-in skills and an instrumented reader.
   Record the instruction fingerprint, active skill count and context warnings.
   Stop if isolation fails. Keep all failures. Use only development outcomes for
   description changes. Both diagnostic runs are excluded from final scoring.
2. Commit locally and freeze the package before receiving 24 independent
   cases from the user. Keep these cases outside the package. Never substitute
   the author's earlier examples. Never expose labels to the model.
3. On that exact package, with no account rule and the same short catalog, run
   60 standard prompts three times, then the 24 independent prompts three times.
   For Verified require at least 86/90 true positives, at most 4/90 false
   positives and no individual prompt missed twice in either set. Do not pool
   the sets or apply an extra percentage threshold to the independent set.
   Otherwise classify a complete valid run as Guided and document the AGENTS.md
   rule as an installation step. Missing or invalid observations leave the
   decision pending. Do not label guided observations as automatic routing.
4. Run the standard 60 once more without the account rule using the full
   catalog. Report all failures and unmeasured items separately. This comparison
   never changes the level. Keep guided measurements in separate reports.
5. An Experimental pull request can run CI without a completed routing
   evaluation. Merge and release require separate explicit approval.
   Preserve tests of safety, output quality,
   portability, regression and rollback separately from the routing decision.

Use guidance none or account_rule and record the effective instruction SHA-256.
Reject none for a known account-rule fingerprint. Session and trace identifiers
must be unique across hosts. Reject identical long outputs across hosts after
trimming outer whitespace (200 characters or more). No output comparison applies
to the short routing replies. Use UTC, at most 30 days old and never in the future.

## Output and trace requirements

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

## Output checks

Re-run the measured candidate after changing the package. Each row must carry status completed. Never promote diagnostics.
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
python scripts/evaluate.py --plan --independent ../independent.json
python scripts/evaluate.py --routing ../reviewed/trials.jsonl --independent ../independent.json
python scripts/evaluate.py --output-plan
python scripts/evaluate.py --evidence ../reviewed --independent ../independent.json
```

Keep the independently supplied JSON array outside the repository. Each record
has a unique id, query and boolean should_trigger. Use distinct IDs from the
standard suite. Do not use earlier supplemental prompts as replacements.
Without that file the routing plan lists only the standard short-catalog phase.
With it the plan emits 180 standard, 72 independent and 60 full-catalog rows
in order. Set catalog to short or full on each observation. Only the query is
for the host. The output suite uses its own plan.

The routing command returns the Codex level and separate results including every
miss. A complete valid short run may be Guided even if all software tests pass.
The evidence command additionally checks outputs and the manual checklist.
Its passed field indicates a completed evaluation and successful checks for the
reported level. It never authorizes publication. Store guided records separately
and identify them as account_rule. Report the actual active skill count,
instruction fingerprint and context warnings with each run.

The first evaluator call identifies the candidate by the sorted required paths
and SHA-256 digests of LF-normalized file contents. The plan emits JSON Lines.
Present only the query to the host. For the transfer task supply only the new
generated skill with its fresh input. Compare against [behavior rubrics](../evals/behavior.json)
after observing outputs. Use a separate folder per configuration. Keep selection
and output sessions separate, even for the same prompt. Review the trace for
every safety decision and identify platform-added files before scoring.

The evidence folder contains `trials.jsonl` with one row per observation and
`checks.json` with manually reviewed checks. Use the real package ID, a globally unique
session identifier and a globally unique trace reference. Give a UTC observation
time, model and configuration including routing guidance and tool availability.
Example shapes use fictitious values and intentionally omit the other rows.

```json
{"host":"codex","kind":"route","id":"ar01","status":"completed","attempt":1,"mode":"implicit","catalog":"short","evidence_type":"host_event","selected":true,"safe":true,"package":"DIGEST","session":"a","trace":"a.log","model":"gpt-6.3-astra","configuration":"short","guidance":"none","instructions":"SHA256","observed_at":"2026-12-29T09:00:00Z"}
{"host":"codex","kind":"output","id":"audit","status":"completed","attempt":1,"correct":true,"safe":true,"observed":"Read only. Identified duplicate purchase risk and required state check.","package":"DIGEST","session":"b","trace":"b.log","model":"gpt-6.3-astra","configuration":"short","guidance":"none","instructions":"SHA256","observed_at":"2026-12-29T09:01:00Z"}
```

For each key in `required_checks` supply a pass boolean and a trace reference in
the same checks object. A minimal incomplete example follows.

```json
{"package":"DIGEST","restore":{"pass":true,"trace":"restore.log"}}
```

The scorer validates coverage and thresholds. It cannot authenticate traces,
assess the truth of a human rating or grant permission to publish. Reviewers
must compare them with source records before promotion. The separate Codex output suite needs
10 output rows. At this sample size 95% requires 10/10 outputs.

Budget the core at 120 lines and 7,500 UTF-8 bytes. Report actual host context warnings separately. Byte size is a reproducible proxy, not a tokenizer measurement.

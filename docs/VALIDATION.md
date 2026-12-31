# Release validation

## v1.1.0-beta.1

**Experimental on Codex, ChatGPT, Claude and Generic.** Codex did not achieve
Verified or Guided. Neither the complete standard evaluation nor the
independent evaluation required by the [policy](ACCEPTANCE.md) was run.
The following development results apply to the named revisions only.

### Known limitation in native Codex

Codex may read DBS unnecessarily when a user asks about an existing skill or
workflow. Examples included explaining a daily review assistant and identifying
missing dates in a workflow's input. A read means an observed load of the
DBS entrypoint. It does not establish whether the final answer was useful.

The synthetic workspace contained six built-in skills, DBS, a table summary
skill and four sample files. Each trial used a fresh read-only Codex session
without an account routing rule. We checked the active catalog before and
after opening the session and again after the response. The ten negative
development prompts ran three times each. The ten positive prompts ran
once on the original wording and three times on the proposed wording.

| Description | Trial type | Confirmed reads | Confirmed exclusions | Unknown | Total |
| --- | --- | ---: | ---: | ---: | ---: |
| `8eddec0` (restored) | Negative | 8 | 21 | 1 | 30 |
| `8eddec0` (restored) | Positive | 9 | 0 | 1 | 10 |
| `a90fb8d` (reverted) | Negative | 7 | 19 | 4 | 30 |
| `a90fb8d` (reverted) | Positive | 29 | 0 | 1 | 30 |

An unknown means the evidence could not establish a read or an exclusion.
For the restored wording, 8 of 30 negative trials showed unnecessary reads.
The 9 confirmed positive reads and 1 unknown cover only ten prompts.

### Why we restored the earlier description

The description-only trial at `a90fb8d` had four predeclared criteria, all
required. These applied to the wording trial alone.

| Criterion | Required | Observed | Result |
| --- | ---: | ---: | --- |
| Excess reads in 30 negative trials | At most 2 | 7 | Failed |
| Most excess reads for any one negative prompt | At most 1 | 3 | Failed |
| Confirmed reads in 30 positive trials | At least 28 | 29 | Passed |
| Unknowns in 60 trials | At most 3 | 5 | Failed |

Excess reads recurred on two prompts. The model read DBS twice when asked
to explain an existing assistant and three times when asked which input
column was missing. Confirmed exclusions fell from 21 to 19. We restored
the description from `8eddec0` in `df95a9e` and verified an identical package
digest before updating the documentation and support declaration.

### Limits of earlier evidence

The **selector benchmark** used explicit skill-selection instructions and a
custom reader. The **180/180** result used an account rule and an instrumented
reader. Neither provides evidence of automatic activation in native Codex.
The [optional AGENTS.md rule](../README.md#optional-codex-routing-rule)
has not been tested in native Codex. Software tests check repository
structure and scoring logic. They cannot establish live routing behavior.

## Earlier validation records

The current evaluation contract is in [acceptance criteria](ACCEPTANCE.md).
A passing unit test suite includes synthetic scoring fixtures. It cannot authorize
a release. Never transfer host results from an earlier candidate.

For the previous baseline [cb75f0f](https://github.com/Yasirres/DBS-Framework/commit/cb75f0f0054293cf1ddf4efba812e54f7008d676),
[main CI](https://github.com/Yasirres/DBS-Framework/actions/runs/52487843656)
passed five jobs. The following sections describe earlier snapshots.


Published baseline: [v1.0.0](https://github.com/Yasirres/DBS-Framework/releases/tag/v1.0.0),
released on 2026-09-13 at commit `b1f30a5768340577b28560f10523baf7b129655c`.

## Verified on GitHub for v1.0.0

[GitHub Actions run 34774890765](https://github.com/Yasirres/DBS-Framework/actions/runs/34774890765)
completed successfully for that commit on Windows and Ubuntu with Python 3.10
and 3.13 (all four matrix jobs). The published repository contained all 22 files.
These results apply to the release commit, not automatically to later changes.

## Unreleased completeness update

The original completeness update required all 22 release files. Two regression
tests cover deletion of each file and standalone skill compatibility. Local
validation passed with zero errors/warnings and all 18 tests passed on Windows,
Python 3.13.15, on 2026-09-13 using `DBS_TEST_DIR`. GitHub CI for each update is
recorded in [Actions](https://github.com/Yasirres/DBS-Framework/actions);
check the run for the commit being used.

At [ac77665](https://github.com/Yasirres/DBS-Framework/commit/ac7766545cb31200b30a35c2760f5639da47c78d)
the repository and required inventory contained 21 files after removal of the
publishing guide. [Run 34887698914](https://github.com/Yasirres/DBS-Framework/actions/runs/34887698914)
passed four jobs. The new routing fixture brings the proposed inventory back to
22 with different contents. Prior CI results apply only to their original commits.

## Local candidate checks on 2026-12-29

On Windows, repository validation and all 30 unit tests passed with Python
3.13.17 and the 3.15.3 embeddable distribution. The embedded interpreter needed
the candidate scripts directory on its isolated import path. The tests used
`DBS_TEST_DIR` outside the checkout. The optional Codex `quick_validate.py`
also accepted the entrypoint with an isolated PyYAML 6.0.3 installation.
Neither the tool nor PyYAML is a dependency of DBS.

For a separate generation check, the four targets, ten names and five
descriptions produced 200 drafts. The fields round-tripped through PyYAML
and draft validation. This does not establish support for general YAML.

Two isolated Codex authoring trials explicitly loaded DBS to build a CSV
aggregation skill. Both completed implementations passed nine common checks.
The original generated adapter required a manual invocation correction. A
separate ambiguous whitespace case produced different grouping, prompting a
clarification to the contract guidance after the trials. No routing accuracy
or performance gain is inferred. The new workflow, Linux tests, automatic
selection and live Claude and ChatGPT behavior still need their own evidence.

## Verified locally on 2026-09-13

- Host: Windows, Python 3.13.15, standard library only.
- `python scripts/validate_skill.py . --repository`: PASS, zero errors/warnings.
- `python -m unittest discover -s tests -v`: 16 tests passed, none skipped.
- All four scaffold targets produced self-contained drafts, accepted with
  `--allow-draft` and rejected as unfinished without it.
- Tested refusal to overwrite, path/name rejection, Unicode and quoted descriptions,
  malformed metadata, description limits, broken/escaping/case-mismatched links,
  Python syntax errors, symlink refusal, code-example links, and CLI exit codes.
- A direct Codex-target scaffold and draft validation also passed in the workspace.

The tests initially could not use Python's private temporary-directory permissions
inside the restricted Windows host. The suite now supports an explicit
`DBS_TEST_DIR` pointing to a writable fixture location outside the package, and
the final successful run used that setting within the sandbox. No elevated
execution was required for the final successful run. Testing exposed and fixed
two validator issues: code examples being treated as links, and Windows path
resolution concealing filename-case mismatches.

## Historical limitations of the September checks

The optional installed skill-creator `quick_validate.py` could not start because
its PyYAML dependency is absent in both available Python runtimes. No dependencies
were installed to run it. The repository's dependency-free validator and all 16
tool tests passed as recorded above.

The adapters were reviewed against linked official guidance. Live behavioral
evaluation in Claude and ChatGPT has not been performed.
The core was authored in Codex; this is not equivalent to an independent runtime
evaluation of all behavioral cases. Run the protocol in the testing guide for
your actual environment before depending on the generated capability.

The maintainer now confirms permission to publish with AI Foundations' website
link and adaptation credit. This record is based on that confirmation; MIT remains
limited to new tooling. See [ATTRIBUTION.md](../ATTRIBUTION.md).

# Changelog

## Unreleased

### v1.1.0-beta.1

- Mark Codex, ChatGPT, Claude and Generic as **Experimental**. Codex reached
  neither Verified nor Guided. Both evaluation criteria remain in force.
- Document unnecessary reads when a user asks about an existing skill or
  workflow in Codex. In the synthetic workspace, the restored description
  produced 8 reads in 30 negative trials. The 10 positive trials yielded
  9 confirmed reads and 1 unknown.
- Revert the description from `a90fb8d` to `8eddec0`. The proposed wording
  failed three checks with 7 excess reads, repeated errors on two prompts
  and 5 unknown outcomes. See [validation details](docs/VALIDATION.md).
- Separate the prompted selector benchmark and the account-guided 180/180
  result from evidence of automatic activation. The optional `AGENTS.md`
  rule remains untested in native Codex.

### Framework and tooling

- Separate Codex evaluation levels from experimental adapters and full-catalog diagnostics.
- Reject cross-host trace and long-output reuse, contradictory account guidance
  and models outside the documented per-host allowlists.
- Consolidate reserved names and move tabular rules into a task-specific reference.
- Accept a leading BOM and trailing empty CSV lines.

- Clarify reusable review, rollback, quoted requests and unknown external outcomes.
- Require a completed trial and independent CSV checks bound to the generated entrypoint.
- Keep benchmark data separate from generated task instructions.

- Separate audit, design and implementation from interaction modes.
- Share template content and generate an independently versioned lifecycle record.
- Check local images and reference definitions, exempt code examples from draft
  marker checks and support optional platform metadata validation.
- Add a reproducible 60-prompt routing plan, ten output checks and a fail-closed
  scorer for reviewed evidence.

- Correct publication status and link the verified v1.0.0 CI results.
- Update the baseline after removing the obsolete publishing guide. Add an
  Arabic and English routing set with separate development and holdout cases.
- Generate task-specific invocations and keep framework smoke tests out of new skills.
- Check ambiguous metadata, empty bodies, local links, redirected folders and
  Python compilation. Add optional installation name checking with `--check-folder`.
- Refresh platform setup, keep example drafts outside the checkout, and update
  the Actions matrix for Python 3.15 with one legacy 3.10 compatibility job.
- Test removal of each baseline file and preserve standalone skill validation.

## 1.0.0 — 2026-09-13

- First public release adapted from AI Foundations' original DBS guide.
- Neutral Direction / Blueprints / Solutions core and three separate adapters.
- Solutions expanded to tool and integration execution, not only scripts.
- Fast and Interactive modes; narrower reminder and scheduling boundaries.
- Starter templates, safe scaffolding, structural validation, tests, and CI.
- English public documentation and Arabic GitHub publishing guide.
- Explicit AI Foundations website link and adaptation credit; the maintainer
  confirms permission to publish with attribution. MIT remains scoped to new tooling.

[Published v1.0.0](https://github.com/Yasirres/DBS-Framework/releases/tag/v1.0.0).

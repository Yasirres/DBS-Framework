# DBS Framework

**Direction / Blueprints / Solutions** — a platform-neutral architecture for
reusable AI skills, agents, and workflow systems.

DBS separates workflow decisions, specialized knowledge, and execution. Maintain
one core and adapt it to **Claude, ChatGPT, and Codex** through small platform
adapters. This is an authoring framework, not a hosted agent runtime or scheduler.

**Origin:** this is an unofficial adaptation of
[The DBS Framework Skill by AI Foundations](https://aifoundations.io/resources/the-dbs-framework-skill).
Credit for the original DBS framework and source skill belongs to AI Foundations.
Developed by this repository's maintainer from their original work, this version
adds platform-neutral guidance, separate adapters, modes, and tooling;
it is not an official AI Foundations release or an endorsed project.

**Attribution and permission:** the maintainer confirms that AI Foundations permits
publication of this adaptation with a link to their website and clear source credit.
See [ATTRIBUTION.md](ATTRIBUTION.md) for that record and [LICENSE](LICENSE) for
the separate MIT scope covering new tooling.

## From request to delivery

```mermaid
flowchart TD
    A["Task classification<br/>Audit · Design · Implement"] --> D["Direction<br/>Contract, decisions, workflow and acceptance criteria"]
    D --> B["Blueprints · optional<br/>Knowledge, rules and references"]
    D --> S["Solutions · optional<br/>Tools, scripts and execution"]
    D -.-> G["Validation gateway<br/>Structure · Behavior · Safety · Output correctness"]
    B --> G
    S --> G
    G --> L["Delivery and lifecycle<br/>Evidence · Versioning · Maintenance"]
    style D fill:#244539,color:#fff
    style B fill:#e1e9dc,color:#111
    style S fill:#e1e8f1,color:#111
```

Audit ends with findings and Design ends with a specification. Implement follows
the complete path. See [release criteria](docs/ACCEPTANCE.md) and
[generated skill maintenance](references/lifecycle.md).

## Support in v1.1.0-beta.1

**Codex, ChatGPT, Claude and Generic are Experimental.** Codex has achieved
neither [Verified nor Guided](docs/ACCEPTANCE.md).

**Known Codex limitation.** Asking what an existing skill or workflow does,
or asking about its input, can cause Codex to read DBS unnecessarily. With
synthetic files and a second skill available, Codex read DBS in **8 of 30
negative trials**. Of 10 positive trials, 9 had a confirmed read and 1 was
unknown. These counts describe the restored description at `8eddec0`.

We reverted the description from `a90fb8d` because unnecessary reads still
recurred and too many trials were inconclusive. The selector benchmark
prompted the model to choose skills. The earlier 180/180 result used account
guidance. Neither establishes automatic activation. See the
[evidence and comparison](docs/VALIDATION.md).

### Optional Codex routing rule

The following `AGENTS.md` rule has not been tested in native Codex. To try it
after installation, add it at the desired scope and preserve unrelated
instructions. Omit it when measuring unassisted routing.

> For requests to create, revise, evaluate or design a reusable AI skill, agent
> or workflow, use $dbs-framework for activation boundaries, contracts and tests.
> Use skill-creator as needed for authoring. Skip one-off tasks, running existing
> capabilities, reminders and scheduling unless DBS is explicitly requested.
> This rule grants no permission to publish, install or schedule.

## Start here

1. Read [SKILL.md](SKILL.md) or provide it to your AI environment.
2. Use the [Claude](references/platforms/claude.md),
   [ChatGPT](references/platforms/chatgpt.md), or
   [Codex](references/platforms/codex.md) adapter for setup and capability mapping.
3. Ask: “Use DBS in Fast Mode to build a reusable monthly report workflow from a
   supplied CSV. Validate totals and deliver a local PDF. Do not publish it.”
4. Review the resulting contract and run representative tests before relying on it.

For a plain chat, explicitly provide the instructions and required references.
For a skill-aware host, install the package using that host's supported location
or import flow. **Adapters are guidance, not installed integrations.** Tools and
permissions depend on the actual environment. See [validation status](docs/VALIDATION.md).

## The architecture

| Layer | Responsibility | Typical form |
| --- | --- | --- |
| Direction | Trigger, decisions, workflow, acceptance criteria | `SKILL.md` |
| Blueprints | Domain rules, style, schemas, examples | `references/` |
| Solutions | Execution and verifiable outputs | Native tools, plugins/connectors, MCP, APIs, scripts, browser/computer use, file generation |

Use only necessary layers. A production capability may need Direction alone,
Direction + Solutions, or all three. Read [principles](references/dbs-principles.md).

**Fast Mode** produces a complete draft from clear inputs with a consolidated
review. **Interactive Mode** resolves consequential uncertainty through focused
questions. Both preserve the user's authorization and host permissions.

DBS applies to designing reusable capabilities. Reminders, running existing
tasks and one-off edits fall outside its intended scope. You can also ask for
DBS explicitly.

## Repository map

```text
dbs-framework/
├── SKILL.md
├── README.md
├── CONTRIBUTING.md
├── LICENSE
├── ATTRIBUTION.md
├── CHANGELOG.md
├── .gitignore
├── .github/workflows/ci.yml
├── references/
│   ├── dbs-principles.md
│   ├── testing-guide.md
│   ├── tabular-data.md
│   └── platforms/{claude,chatgpt,codex}.md
├── templates/
│   ├── generic-skill-template.md
│   ├── claude-skill-template.md
│   ├── chatgpt-skill-template.md
│   └── codex-skill-template.md
├── scripts/{validate_skill,scaffold_skill}.py
├── tests/test_tools.py
├── evals/routing.json
└── docs/VALIDATION.md
```

## Generate a starter

Use a supported Python version such as 3.13 or 3.15. The scripts retain Python
3.10 compatibility and use the standard library. Run from the
repository root (Windows users can substitute `py` for `python` if needed):

```sh
python scripts/scaffold_skill.py monthly-report --output ../dbs-drafts --platform codex --description "Create monthly reports from supplied CSV data when a report is requested."
python scripts/validate_skill.py ../dbs-drafts/monthly-report --allow-draft --check-folder
```

Choose `generic`, `claude`, `chatgpt`, or `codex`. The generator creates a new
directory and refuses an existing destination. It does not install anything or
generate task-specific implementation. Complete the TODOs and lifecycle record before normal validation.
Use the shared template with one platform extension when applicable. Remove unused optional sections.
Templates carry starter markers intentionally. Generated platform packages contain
a local adapter and do not depend on a remote DBS repository at runtime.
Use a writable draft directory outside the checkout. The repository check scans
nested skills too. After completing the draft, remove `--allow-draft` and run the
skill on representative inputs. Use `--check-folder` on the installation folder
to require an exact name match. A Git checkout may have a different name.

Validate this repository and run tests:

```sh
python scripts/validate_skill.py . --repository
python -m unittest discover -s tests -v
```

The validator uses a documented, restricted frontmatter profile, not a full YAML
parser. Read [testing and limitations](references/testing-guide.md) before using
it to check packages with platform-specific metadata.

The [Arabic and English routing cases](evals/routing.json) measure whether a host
selects DBS for natural requests. Unit tests exercise the evaluator using synthetic evidence.
Run the [behavioral protocol](references/testing-guide.md#behavioral-evaluation-protocol)
on the target host to compare skill versions.

## Publish and contribute

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution and compatibility checks.

Published release: [**v1.0.0**](https://github.com/Yasirres/DBS-Framework/releases/tag/v1.0.0),
released on 2026-09-13. Changes after that release are recorded under Unreleased
in [CHANGELOG.md](CHANGELOG.md). Adapted from AI Foundations' DBS
skill architecture guide supplied by the user. The original Direction / Blueprints /
Solutions model and progressive disclosure are preserved; shared instructions are
now platform-neutral.

## License

[MIT](LICENSE) covers only the newly authored Python scripts, Python tests, and
CI configuration. The adapted documentation and templates are not offered under
MIT: the reported permission covers publication with attribution, not MIT
relicensing of the original material. See [ATTRIBUTION.md](ATTRIBUTION.md).
Vendor services and third-party integrations have their own terms.

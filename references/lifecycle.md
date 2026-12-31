# Maintaining a generated skill

Use a small `lifecycle.json` alongside the entrypoint. The generator initializes
a draft. Keep product versions independent of this framework. Increment patch
for compatible fixes, minor for compatible capabilities and major for incompatible
inputs, outputs or permissions. Record the change, date and previous version.

```json
{
  "schema": 1,
  "name": "row-check",
  "version": "1.0.1",
  "platform": "generic",
  "dependencies": [{"name": "CSV reader", "version": "3.13", "permission": "local read", "fallback": "accept pasted rows"}],
  "regression_cases": [{"input": "id,qty\nA,-1", "expected": "reject line 2"}],
  "rollback": "Restore reviewed 1.0.0 from the local archive and repeat the negative-quantity test."
}
```

Use an empty dependency list when none are required. Record an explicit capability
check for an unversioned host tool. Never store credentials. For the first version,
document removing the new install and restoring the pre-install configuration.
Use `validate_skill.py PATH --check-lifecycle` for a strict check. The ordinary
validator also checks a present manifest, with warnings for incomplete draft fields
only in draft mode. Keep package release evidence outside the installed folder.

Before updating, capture the complete prior tree and settings, verify their
digests, and rehearse restoration in a separate empty location. Compare the
restored files, validate the restored package and rerun its regression cases.
Use synthetic data. Test missing tools, input attacks and ambiguous writes.
A file restore cannot undo an external action. Record host-specific recovery
steps and verify externally observable state before any retry.

Release only after reviewing scope, structure, behavior, safety and correctness.
Archive model, configuration, version, exact digest, outcomes, limitations and
a rollback target. On regression stop rollout, restore the verified prior version
where authorized and rerun checks. Re-evaluate after changing a dependency,
prompt, permissions or model.

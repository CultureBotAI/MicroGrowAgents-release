# Mypy ownership scopes

Type checking follows the support boundary instead of treating the distributed package,
tests, production commands, and historical research scripts as one equivalent surface.

| Scope | Target | Policy |
|---|---|---|
| shipped source | `src/microgrowagents/` | plain mypy; zero errors; no baseline |
| tests | `tests/` | separate shrinking baseline |
| maintained scripts | paths in `config/mypy_maintained_scripts.txt` | separate shrinking baseline |
| historical scripts | paths in `config/mypy_historical_scripts.txt` | classified, not a supported typing claim |

`scripts/check_mypy_scopes.py` fails if a script is missing from the two manifests, appears
in both, or no longer exists. A new script therefore cannot enter an implicit catch-all.
Maintained means directly invoked by a current command, CI workflow, or the shipped package;
the historical list contains versioned generators, demonstrations, migrations, and one-off
analysis utilities that are retained for reproducibility but are not maintained interfaces.

Commands:

```bash
just mypy                 # plain blocking check for shipped source
just mypy-scopes          # all enforced scopes + classification
just mypy-scopes-update   # bank reductions; refuses new signatures
```

Generated LinkML code remains excluded explicitly in `mypy.ini`. Five clean maintained
modules additionally enable `disallow_untyped_defs`; expand that list as annotations are
completed. The package does not ship `py.typed` yet: zero errors under the current mypy
configuration is not a promise that every public API is fully typed.

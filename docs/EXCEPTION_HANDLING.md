# Exception handling policy

MicroGrowAgents crosses network, database, filesystem, subprocess, parser, and optional
dependency boundaries. Exceptions are expected at those boundaries; silently converting
them into a successful empty result is not.

## Required behavior

- Catch the narrow exception types an operation is expected to raise.
- Translate exceptions only at a subsystem or user-facing boundary and preserve the cause
  with `raise ... from error`.
- A genuine absence (for example, an API's documented not-found response) may be represented
  as no result. A timeout, malformed response, parser error, or implementation failure must
  be represented as a failed/degraded operation.
- When a workflow intentionally continues, call `report_degraded_operation()` before the
  fallback. Public agent execution adds those records to `_degraded_operations`, and the
  provenance result sees the field before the session is persisted.
- Set `MGA_STRICT_FAILURES=1` in diagnostic or CI runs to raise
  `DegradedOperationError` instead of using a fallback. The original exception is chained
  as the cause.

## Inventory and enforcement

Run the current classification with:

```bash
uv run python scripts/check_exception_policy.py --inventory
```

The inventory groups broad handlers as boundary translation, observable retry/fallback,
optional capability probe, or silent failure. This is a behavior inventory, not an
endorsement of every remaining broad catch. Narrowing legacy boundary catches remains
preferred whenever the dependency contract is known.

`just check-exception-policy` rejects every bare or `BaseException` handler. It also fails
when an `Exception` handler uses `pass`, `continue`, `None`, `False`, zero, or an empty
container without first making the failure observable. It is part of `just test`, so the
accepted silent-failure count is zero rather than a mutable baseline.

Representative regression coverage verifies structured agent output, strict-mode exception
chaining, malformed tabular validation, and the AST gate itself.

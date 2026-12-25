"""Observable handling for operations that degrade instead of aborting.

Callers may retain a legacy fallback value, but they must also report why the
operation failed.  Agent execution captures these records in its structured
result.  ``MGA_STRICT_FAILURES=1`` turns the same boundary into an exception,
which is useful in CI and diagnostic runs.
"""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from typing import Any, Iterator


logger = logging.getLogger(__name__)
_ACTIVE_FAILURES: ContextVar[list["DegradedOperation"] | None] = ContextVar(
    "microgrowagents_degraded_operations", default=None
)


@dataclass(frozen=True)
class DegradedOperation:
    """A failed operation whose caller continued with reduced capability."""

    operation: str
    status: str
    exception_type: str
    message: str
    context: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return the JSON-compatible representation used in agent output."""
        return asdict(self)


class DegradedOperationError(RuntimeError):
    """Raised when strict failure mode forbids a degraded fallback."""

    def __init__(self, operation: str, error: BaseException):
        self.operation = operation
        super().__init__(
            f"{operation} failed with {type(error).__name__}: {error}"
        )


def strict_failures_enabled() -> bool:
    """Whether degraded operations must raise instead of returning fallbacks."""
    return os.environ.get("MGA_STRICT_FAILURES", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


@contextmanager
def capture_degraded_operations() -> Iterator[list[DegradedOperation]]:
    """Collect this boundary's failures and propagate them once to its parent."""
    failures: list[DegradedOperation] = []
    parent = _ACTIVE_FAILURES.get()
    token = _ACTIVE_FAILURES.set(failures)
    try:
        yield failures
    finally:
        _ACTIVE_FAILURES.reset(token)
        if parent is not None:
            parent.extend(failures)


def report_degraded_operation(
    operation: str,
    error: BaseException,
    **context: Any,
) -> DegradedOperation:
    """Record an explicit degraded result or raise in strict mode.

    The original exception is retained as ``__cause__`` in strict mode.  In
    normal mode the record is logged and, when inside an agent execution,
    attached to the returned result by :class:`~microgrowagents.agents.BaseAgent`.
    """
    if strict_failures_enabled():
        raise DegradedOperationError(operation, error) from error

    failure = DegradedOperation(
        operation=operation,
        status="failed",
        exception_type=type(error).__name__,
        message=str(error),
        context=context,
    )
    active = _ACTIVE_FAILURES.get()
    if active is not None:
        active.append(failure)
    logger.warning(
        "degraded operation %s (%s): %s",
        operation,
        failure.exception_type,
        failure.message,
    )
    return failure

"""Shared fallback serializer for ``json.dumps(..., default=...)``.

Agent and skill results routinely carry rich Python objects -- dataclasses,
sets, pandas DataFrames/Series -- that ``json.dumps`` cannot serialize on its
own. Any persistence or formatting path that calls ``json.dumps`` on
arbitrary agent/skill output needs this fallback, or it crashes on the first
result that happens to carry one of these types (#627, #628).
"""

from dataclasses import asdict, is_dataclass
from typing import Any

try:
    import pandas as pd
except ImportError:  # pragma: no cover - pandas is a hard dependency in practice
    pd = None  # type: ignore[assignment]


def json_default(obj: Any) -> Any:
    """Fallback for ``json.dumps(..., default=json_default)``.

    Converts common non-serializable result types to JSON-friendly
    structures; falls back to ``str`` so serialization never crashes on an
    unexpected type.
    """
    if pd is not None and isinstance(obj, pd.DataFrame):
        return {
            "__type__": "DataFrame",
            "shape": list(obj.shape),
            "columns": list(obj.columns.astype(str)),
        }
    if pd is not None and isinstance(obj, pd.Series):
        return {
            "__type__": "Series",
            "length": len(obj),
            "name": str(obj.name) if obj.name is not None else None,
        }
    if is_dataclass(obj) and not isinstance(obj, type):
        return asdict(obj)
    if isinstance(obj, (set, frozenset)):
        return sorted(obj, key=str)
    if hasattr(obj, "__dict__"):
        return vars(obj)
    return str(obj)

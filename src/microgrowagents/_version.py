"""Resolve the installed MicroGrowAgents distribution version."""

from importlib.metadata import PackageNotFoundError, version
import re


_DISTRIBUTION_NAME = "microgrowagents"
_FALLBACK_VERSION = "0.0.0"
_RELEASE_PATTERN = re.compile(r"^(?:[0-9]+!)?([0-9]+(?:\.[0-9]+)*)")


def _release_tuple(version_string: str) -> tuple[int, ...]:
    """Return the numeric PEP 440 release components from ``version_string``.

    Epoch, pre-release, post-release, development, and local metadata do not
    change the release tuple. For example, ``1.2.0.post3.dev0+abc`` maps to
    ``(1, 2, 0)``.

    Raises:
        ValueError: If ``version_string`` has no valid numeric release segment.
    """
    match = _RELEASE_PATTERN.match(version_string)
    if match is None:
        raise ValueError(f"Invalid PEP 440 version: {version_string!r}")
    return tuple(int(component) for component in match.group(1).split("."))

try:
    __version__ = version(_DISTRIBUTION_NAME)
except PackageNotFoundError:
    __version__ = _FALLBACK_VERSION

__version_tuple__ = _release_tuple(__version__)

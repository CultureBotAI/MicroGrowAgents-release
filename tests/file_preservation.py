"""Shared metadata projection for caller-owned object preservation (#1265, #1277)."""

from __future__ import annotations

import os


UNCHANGED_FIELDS = ("st_mode", "st_ino", "st_dev", "st_nlink", "st_uid", "st_gid", "st_size",
                    "st_mtime_ns", "st_ctime_ns")


def unchanged_fields(status: os.stat_result) -> dict[str, int]:
    """Keep identity and change metadata, excluding observational access time.

    A read can move st_atime without touching the object; background scanner reads
    made preservation checks flaky (#1265). Nanosecond mtime and ctime still detect
    identical-byte rewrites. Named fields identify the difference on failure.
    """
    return {name: getattr(status, name) for name in UNCHANGED_FIELDS}

"""Exclusive publication shared by immutable report writers."""
from __future__ import annotations

import ctypes
import errno
import os
import sys


def rename_exclusively(parent: int, source: str, destination: str) -> None:
    """Atomically rename within one directory FD without replacing any entry."""
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        rename = getattr(libc, "renameatx_np", None)
        flag = 0x00000004  # RENAME_EXCL, also used by benchmark_uncertainty.py.
    elif sys.platform.startswith("linux"):
        rename = getattr(libc, "renameat2", None)
        flag = 1  # RENAME_NOREPLACE.
    else:
        rename = None
        flag = 0
    if rename is None:
        raise OSError(errno.ENOTSUP, "Exclusive directory publication unavailable")
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(parent, os.fsencode(source), parent, os.fsencode(destination), flag) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))

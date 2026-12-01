"""Load the compiled search, if cpp/build.py has been run. Otherwise the pure Python search is used."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from elf.model import Plan

_MAX_STEPS = 4096
_LIBRARY = None
_TRIED = False


def _library_path() -> Path:
    name = "elf_fast.dll" if sys.platform == "win32" else "libelf_fast.dylib" if sys.platform == "darwin" else "libelf_fast.so"
    return Path(__file__).resolve().parents[1] / "cpp" / name


def load():
    """Open the compiled search. A missing or unloadable DLL is not an error: Python searches instead."""
    global _LIBRARY, _TRIED
    if _TRIED:
        return _LIBRARY
    _TRIED = True
    path = _library_path()
    if not path.exists():
        return None
    try:
        library = ctypes.CDLL(str(path))
    except OSError:
        library = _load_from_ascii_copy(path)
        if library is None:
            return None
    library.elf_compute.argtypes = [
        ctypes.c_char,
        ctypes.c_int64,
        ctypes.c_int64,
        ctypes.c_int64,
        ctypes.POINTER(ctypes.c_int64),
    ]
    library.elf_compute.restype = ctypes.c_int
    library.elf_plan_forward.argtypes = [
        ctypes.POINTER(ctypes.c_int64),
        ctypes.c_int,
        ctypes.c_int64,
        ctypes.c_int64,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int64),
        ctypes.POINTER(ctypes.c_char),
        ctypes.POINTER(ctypes.c_int64),
        ctypes.POINTER(ctypes.c_int64),
        ctypes.c_int,
    ]
    library.elf_plan_forward.restype = ctypes.c_int
    _LIBRARY = library
    return library


def _load_from_ascii_copy(path: Path):
    """Windows refuses some DLLs when a folder name is not English, for example Desktop\\ΑΠΘ."""
    import shutil
    import tempfile

    try:
        str(path).encode("ascii")
        return None
    except UnicodeEncodeError:
        pass
    try:
        temp = Path(tempfile.gettempdir()) / path.name
        shutil.copyfile(path, temp)
        return ctypes.CDLL(str(temp))
    except OSError:
        return None


def available() -> bool:
    return load() is not None


def compute(op: str, a: int, b: int, limit: int) -> int | None:
    library = load()
    if library is None:
        return None
    out = ctypes.c_int64()
    ok = library.elf_compute(op.encode("ascii"), a, b, limit, ctypes.byref(out))
    if not ok:
        return None
    return int(out.value)


def plan_forward(
    have: set[int],
    target: int,
    limit: int,
    depth: int,
    keep: int,
    partner_cap: int,
) -> Plan | None | bool:
    """A plan, None when no plan exists, or False when the library is missing or the buffer was too small."""
    library = load()
    if library is None or limit > 2**63 - 1 or any(value > 2**63 - 1 for value in have) or target > 2**63 - 1:
        return False
    raw = [value for value in have if value > 0]
    have_buffer = (ctypes.c_int64 * len(raw))(*raw)
    values = (ctypes.c_int64 * _MAX_STEPS)()
    ops = (ctypes.c_char * _MAX_STEPS)()
    lefts = (ctypes.c_int64 * _MAX_STEPS)()
    rights = (ctypes.c_int64 * _MAX_STEPS)()
    count = library.elf_plan_forward(
        have_buffer,
        len(raw),
        target,
        limit,
        depth,
        keep,
        partner_cap,
        values,
        ops,
        lefts,
        rights,
        _MAX_STEPS,
    )
    if count == -2:
        return False
    if count < 0:
        return None
    plan: Plan = []
    for index in range(count):
        op = ops[index]
        if isinstance(op, bytes):
            op = op.decode("ascii")
        plan.append((int(values[index]), op, int(lefts[index]), int(rights[index])))
    return plan
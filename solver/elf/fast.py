"""Load cpp/plan.dll and nothing else."""

from __future__ import annotations

import ctypes
from pathlib import Path

_lib = None
ROOT = Path(__file__).resolve().parents[1]
DLL = ROOT / "cpp" / "plan.dll"


class PlanStep(ctypes.Structure):
    """Same memory layout as PlanStep in plan.cpp. One instruction."""
    _fields_ = [
        ("value", ctypes.c_int64),
        ("op", ctypes.c_char),
        ("left", ctypes.c_int64),
        ("right", ctypes.c_int64),
    ]


def load():
    """Open plan.dll once. Fail if it is missing or is not version 3."""
    global _lib
    if _lib is not None:
        return _lib
    if not DLL.exists():
        raise FileNotFoundError(
            f"missing {DLL}\n"
            "g++ -O3 -std=c++17 -shared -static -o cpp/plan.dll cpp/plan.cpp"
        )
    _lib = ctypes.CDLL(str(DLL))
    try:
        version_fn = _lib.elf_version
    except AttributeError as exc:
        raise RuntimeError(f"{DLL} has no elf_version. Recompile plan.cpp.") from exc
    version_fn.restype = ctypes.c_int
    version = version_fn()
    if version != 3:
        raise RuntimeError(f"{DLL} is version {version}, expected 3. Recompile plan.cpp.")
    _lib.elf_plan.argtypes = [
        ctypes.POINTER(ctypes.c_int64),
        ctypes.c_int,
        ctypes.c_int64,
        ctypes.c_int64,
        ctypes.POINTER(PlanStep),
        ctypes.c_int,
    ]
    _lib.elf_plan.restype = ctypes.c_int
    print(f"using {DLL} version {version}", flush=True)
    return _lib


def plan(have: set[int], target: int, limit: int) -> list:
    """Ask C++ for the steps that create `target` from `have`."""
    lib = load()
    have_list = [v for v in have if v > 0]
    if not have_list:
        return []
    n = len(have_list)
    arr = (ctypes.c_int64 * n)(*have_list)
    out = (PlanStep * 256)()
    steps = lib.elf_plan(arr, n, ctypes.c_int64(target), ctypes.c_int64(limit), out, 256)
    if steps <= 0:
        return []
    return [
        (int(out[i].value), out[i].op.decode("ascii"), int(out[i].left), int(out[i].right))
        for i in range(steps)
    ]
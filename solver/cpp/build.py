"""Compile cpp/fast.cpp into a library the Python solver can load.

Linux and macOS:  python cpp/build.py
Windows, from the solver folder, in a Visual Studio developer prompt
or any prompt where g++ or cl is on PATH:

    python cpp/build.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "fast.cpp"


def _library_name() -> str:
    if sys.platform == "win32":
        return "elf_fast.dll"
    if sys.platform == "darwin":
        return "libelf_fast.dylib"
    return "libelf_fast.so"


def _run(command: list[str]) -> None:
    print(" ".join(command))
    subprocess.check_call(command)


def main() -> None:
    output = ROOT / _library_name()
    gxx = shutil.which("g++") or shutil.which("clang++")
    if gxx is not None:
        shared = ["-shared"] if sys.platform != "darwin" else ["-shared", "-undefined", "dynamic_lookup"]
        if sys.platform == "darwin":
            shared = ["-dynamiclib"]
        _run([gxx, "-O3", "-std=c++17", "-fPIC", *shared, str(SOURCE), "-o", str(output)])
        print(output)
        return
    cl = shutil.which("cl")
    if cl is not None and sys.platform == "win32":
        _run([cl, "/nologo", "/O2", "/LD", "/EHsc", "/std:c++17", str(SOURCE), f"/Fe:{output}"])
        print(output)
        return
    raise SystemExit("No C++ compiler found. Install g++ or run this from a Visual Studio developer prompt.")


if __name__ == "__main__":
    main()
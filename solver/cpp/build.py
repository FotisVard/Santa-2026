"""Compile cpp/fast.cpp into a library the Python solver can load.

Windows, from the solver folder:

    python cpp/build.py

MinGW cannot write the DLL when a parent folder has non-English letters
(for example Desktop\\ΑΝΘ). The build then compiles in the temp folder and
copies the DLL back.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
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


def _needs_ascii_temp(path: Path) -> bool:
    try:
        str(path).encode("ascii")
    except UnicodeEncodeError:
        return True
    return False


def main() -> None:
    output = ROOT / _library_name()
    gxx = shutil.which("g++") or shutil.which("clang++")
    if gxx is not None:
        shared = ["-shared"] if sys.platform != "darwin" else ["-dynamiclib"]
        if _needs_ascii_temp(output):
            with tempfile.TemporaryDirectory() as temp_name:
                temp = Path(temp_name)
                source = temp / "fast.cpp"
                built = temp / _library_name()
                shutil.copyfile(SOURCE, source)
                _run([gxx, "-O3", "-std=c++17", "-fPIC", *shared, str(source), "-o", str(built)])
                shutil.copyfile(built, output)
        else:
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

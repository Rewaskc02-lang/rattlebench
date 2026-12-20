"""Read-only checks for the supported local grading setup."""

import os
from pathlib import Path
import platform
import shutil
import subprocess


def checks() -> list[tuple[bool, str]]:
    system, arch = platform.system(), platform.machine()
    results = [(system == "Linux" and arch == "x86_64", f"Linux x86-64 (found {system} {arch})")]
    try:
        flags = Path("/proc/cpuinfo").read_text().split()
    except OSError:
        flags = []
    results.append(("avx2" in flags, "AVX2 reported by Linux"))
    results.append((bool(shutil.which("gcc")), "GCC on PATH"))
    try:
        version = subprocess.check_output(
            ["bazel", "--version"], text=True, stderr=subprocess.STDOUT, timeout=15,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        version = "unavailable"
    results.append((version == "bazel 9.3.1", f"Bazel 9.3.1 (found {version})"))
    home = os.getenv("RATTLE_HOME")
    installation = Path(home) / "rattle" if home else None
    results.append((
        bool(installation and (installation / "MODULE.bazel").is_file()
             and os.access(installation / "build/rattle", os.X_OK)),
        "RATTLE_HOME contains a built Rattle module",
    ))
    return results

"""Build a wheel for this platform with the compiled worker inside.

Needs Blood and `pip install wheel`. The result in dist/ needs neither.
"""
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

from build_worker import ROOT, build


def platform_tag(binary):
    """Name the oldest system the binary supports, read from the binary itself."""
    machine = platform.machine()
    if sys.platform == "darwin":
        header = subprocess.run(
            ["otool", "-l", str(binary)], check=True, capture_output=True, text=True
        ).stdout
        major, minor = re.search(r"\bminos (\d+)\.(\d+)", header).groups()
        return f"macosx_{major}_{minor}_{machine}"
    if sys.platform == "linux":
        data = binary.read_bytes()
        if b"GLIBC_ABI_DT_RELR" in data:
            raise SystemExit("The worker has packed relocations, which need glibc 2.36")
        needed = re.findall(rb"GLIBC_(\d+)\.(\d+)", data)
        major, minor = max((int(a), int(b)) for a, b in needed)
        return f"manylinux_{major}_{minor}_{machine}"
    raise SystemExit(f"Unsupported platform: {sys.platform}")


def main():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        # Build from a copy so the checkout never holds a bundled worker.
        stage = Path(tmp) / "sdk"
        shutil.copytree(ROOT / "sdk/python", stage,
                        ignore=shutil.ignore_patterns("build", "*.egg-info", "__pycache__"))
        shutil.copy(ROOT / "LICENSE", stage)
        bundle = stage / "src/bloodvector/_worker"
        worker = bundle / "bloodvector-worker"
        env = dict(os.environ)
        if sys.platform == "linux":
            # Blood targets recent CPUs by default, and packs relocations in a way
            # that needs glibc 2.36. Published wheels must run on older systems.
            env.update(BLOOD_CPU="generic", BLOOD_NO_RELR="1")
        build(worker, env)
        # The worker contains Blood's runtime, so ship its notices too.
        toolchain = Path(shutil.which("blood")).resolve().parent
        for name in ("LICENSE", "THIRD-PARTY-NOTICES.md", "UNICODE-LICENSE.txt"):
            shutil.copy(toolchain / name, bundle / f"BLOOD-{name}")
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-w", tmp, str(stage)],
                       check=True)
        wheel, = Path(tmp).glob("*.whl")
        tagged = subprocess.run(
            [sys.executable, "-m", "wheel", "tags", "--platform-tag", platform_tag(worker), str(wheel)],
            check=True, capture_output=True, text=True,
        ).stdout.split()[-1]
        shutil.copy(Path(tmp) / tagged, dist)
    print(f"Built {dist / tagged}")


if __name__ == "__main__":
    main()

"""Compile and run a standalone Blood benchmark without changing the engine."""
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "engine/src", root / "src")
        shutil.copy(ROOT / "benchmarks/hnsw.blood", root / "src/benchmark.blood")
        (root / "package.blood").write_text(
            'Package { name: "bloodvector", src: "src", caps: [.Fs, .Stdio, .Clock] }\n'
        )
        binary = str(root / "benchmark")
        subprocess.run(["blood", "build", "bloodvector.main", "--release", "-o", binary],
                       cwd=root, check=True)
        subprocess.run([binary], cwd=root, check=True)


if __name__ == "__main__":
    main()

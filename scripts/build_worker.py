"""Build the local Python SDK worker from the current Blood checkout."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def build(output, env=None):
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        binary = Path(tmp) / output.name
        subprocess.run(
            ["blood", "build", "worker.main", "--release", "-o", str(binary)],
            cwd=ROOT / "engine", check=True, env=env,
        )
        binary.replace(output)


def main():
    output = ROOT / "build" / "bloodvector-worker"
    build(output)
    print(f"Built {output}")


if __name__ == "__main__":
    main()

"""Build the local Python SDK worker from the current Blood checkout."""
from pathlib import Path
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / "build" / "bloodvector-worker"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        binary = Path(tmp) / output.name
        subprocess.run(
            ["blood", "build", "worker.main", "--release", "-o", str(binary)],
            cwd=root / "engine", check=True,
        )
        binary.replace(output)
    print(f"Built {output}")


if __name__ == "__main__":
    main()

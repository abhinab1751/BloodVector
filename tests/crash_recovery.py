"""Run manually on macOS/Linux with Blood installed. Only uses a temporary copy."""

from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time

ENGINE = Path(__file__).resolve().parents[1] / "engine"
PROBE = """
namespace bloodvector

pub fn main() -> u8 needs { std.sys.Fs } {
    run_probe() ?? 1u8
}

priv fn run_probe() -> u8 needs { std.sys.Fs } fails { std.sys.IoError, StoreError, JournalError } {
    if !std.sys.Fs.exists("ready")? {
        let db = DiskStore.open("data")?
        defer DiskStore.close(move db)
        db.create_collection("docs", 2u32)?
        db.insert("docs", "keep", [1.0, 2.0])?
        db.insert("docs", "remove", [3.0, 4.0])?
        db.checkpoint(0)?
        db.update("docs", "keep", [-5.0, 6.0])?
        db.delete("docs", "remove")?
        db.insert_many("docs", [
            Record { id: "batch-1", values: [1.0f32, 1.0].to_vec() },
            Record { id: "batch-2", values: [2.0f32, 1.0].to_vec() },
        ])?
        std.sys.Fs.write("ready", Vec.new<u8>())?
        loop {
            if std.sys.Fs.exists("stop")? { break }
        }
    } else {
        let db = DiskStore.open("data")?
        defer DiskStore.close(move db)
        assert db.count("docs")? == 3
        assert db.get("docs", "keep")?[0] == -5.0
        assert db.get("docs", "batch-2")?[0] == 2.0
        db.insert("docs", "remove", [7.0, 8.0])?
        assert db.count("docs")? == 4
    }
    0u8
}
"""


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ENGINE / "src", root / "src")
        shutil.copy(ENGINE / "package.blood", root)
        (root / "src/probe.blood").write_text(PROBE)
        (root / "data").mkdir()
        binary = str(root / "probe")
        subprocess.run(["blood", "build", "bloodvector.main", "-o", binary], cwd=root, check=True)
        writer = subprocess.Popen([binary], cwd=root)
        try:
            deadline = time.monotonic() + 45
            while not (root / "ready").exists():
                if writer.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Writer did not acknowledge the test writes")
                time.sleep(0.01)
        finally:
            if writer.poll() is None:
                writer.kill()
            writer.wait()
        if writer.returncode != -signal.SIGKILL:
            raise RuntimeError("Writer exited before the crash probe")
        subprocess.run([binary], cwd=root, timeout=10, check=True)
        print("Reopened after SIGKILL and verified checkpoint, update, deletion, batch and reinsertion.")


if __name__ == "__main__":
    main()

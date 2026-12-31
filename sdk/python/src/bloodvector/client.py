"""Synchronous BV04 client. No network listener or Python database fallback."""

import os
from pathlib import Path
import struct
import subprocess
import threading
import time
import weakref
from typing import Callable, Iterable

from .models import SearchHit

_MAX_FRAME = 64 * 1024 * 1024
_U64 = struct.Struct("<Q")
_F64 = struct.Struct("<d")


class BloodVectorError(Exception):
    """Engine rejected an operation. Inspect code for the stable reason."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class WorkerError(RuntimeError):
    """The local worker is unavailable or its protocol was interrupted."""


def _uint(value: int, bits: int = 64) -> bytes:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < 1 << bits:
        raise ValueError(f"expected an unsigned {bits}-bit integer")
    return value.to_bytes(bits // 8, "little")


def _text(value: str) -> bytes:
    if not isinstance(value, str):
        raise TypeError("collection names and record IDs must be strings")
    raw = value.encode("utf-8")
    return _uint(len(raw)) + raw


def _vector(values: Iterable[float]) -> bytes:
    if isinstance(values, (str, bytes, bytearray)):
        raise TypeError("expected an iterable of numbers")
    items = tuple(values)
    if len(items) > _MAX_FRAME // 4:
        raise ValueError("vector exceeds frame limit")
    try:
        return struct.pack(f"<{len(items)}f", *items)
    except (struct.error, OverflowError) as exc:
        raise ValueError("expected float32 components") from exc


def _shutdown(process):
    try:
        process.stdin.close()
    except OSError:
        pass
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    finally:
        process.stdout.close()


def _worker_path(worker):
    configured = worker or os.environ.get("BLOODVECTOR_WORKER")
    if configured:
        return Path(configured).expanduser().resolve()
    source = Path(__file__).resolve()
    bundled = source.parent / "_worker" / "bloodvector-worker"
    if bundled.is_file():
        return bundled
    if len(source.parents) > 4 and source.parents[3].name == "sdk":
        return source.parents[4] / "build" / "bloodvector-worker"
    raise WorkerError(
        "This install has no worker for your platform. Install a prebuilt wheel, "
        "or build a worker and set BLOODVECTOR_WORKER to its path."
    )


class BloodVector:
    """One local database directory, exclusively held until close()."""

    def __init__(self, path, *, worker=None, clock: Callable[[], float] = time.time):
        self._clock = clock
        executable = _worker_path(worker)
        if not executable.is_file():
            raise WorkerError(f"Missing worker at {executable}. Run python scripts/build_worker.py")
        directory = Path(path).expanduser().resolve()
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._process = subprocess.Popen(
            [str(executable)], cwd=directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        )
        self._cleanup = weakref.finalize(self, _shutdown, self._process)
        try:
            if self._receive() != b"BV04":
                raise WorkerError("Incompatible worker. Rebuild it from this checkout.")
        except BaseException:
            self.close()
            raise

    def close(self):
        with self._lock:
            self._cleanup()

    def __enter__(self):
        if not self._cleanup.alive:
            raise WorkerError("Database is closed")
        return self

    def __exit__(self, *exc):
        self.close()

    def _read(self, size):
        data = self._process.stdout.read(size)
        if len(data) != size:
            raise WorkerError("Worker stopped unexpectedly. Reopen and verify pending writes.")
        return data

    def _receive(self):
        size, = _U64.unpack(self._read(8))
        if not 1 <= size <= _MAX_FRAME:
            raise WorkerError("Invalid worker response length")
        response = self._read(size)
        if response[0] == 1:
            raise BloodVectorError(response[1:].decode("ascii"))
        if response[0] != 0:
            raise WorkerError("Invalid worker response status")
        return response[1:]

    def _request(self, op, *parts):
        size = 1 + sum(map(len, parts))
        if size > _MAX_FRAME:
            raise ValueError("request exceeds 64 MiB")
        with self._lock:
            if not self._cleanup.alive:
                raise WorkerError("Database is closed")
            try:
                self._process.stdin.write(_uint(size) + bytes([op]) + b"".join(parts))
                self._process.stdin.flush()
                return self._receive()
            except BloodVectorError as exc:
                if exc.code in {"StorageIO", "ReopenRequired", "InvalidFrame"}:
                    self._cleanup()
                raise
            except BaseException as exc:
                self._cleanup()
                if isinstance(exc, OSError):
                    raise WorkerError("Worker I/O failed. Reopen and verify pending writes.") from exc
                raise

    def create_collection(self, name: str, dimension: int) -> None:
        self._request(1, _text(name), _uint(dimension, 32))

    def drop_collection(self, name: str) -> None:
        self._request(2, _text(name))

    def insert(self, name: str, record_id: str, vector: Iterable[float]) -> None:
        self._request(3, _text(name), _text(record_id), _vector(vector))

    def insert_many(self, name: str, records: Iterable[tuple[str, Iterable[float]]]) -> None:
        """Save (record_id, vector) pairs with one disk sync. Saves all of them or none.

        One call can send up to 64 MiB, about 40,000 vectors of 384 dimensions.
        """
        rows = []
        size = 0
        for record_id, vector in records:
            data = _vector(vector)
            row = _text(record_id) + _uint(len(data) // 4) + data
            size += len(row)
            if size > _MAX_FRAME:
                raise ValueError("batch exceeds 64 MiB. Split it into smaller batches")
            rows.append(row)
        self._request(19, _text(name), _uint(len(rows)), *rows)

    def update(self, name: str, record_id: str, vector: Iterable[float]) -> None:
        self._request(4, _text(name), _text(record_id), _vector(vector))

    def delete(self, name: str, record_id: str) -> None:
        self._request(5, _text(name), _text(record_id))

    def get(self, name: str, record_id: str) -> list[float]:
        data = self._request(6, _text(name), _text(record_id))
        return list(struct.unpack(f"<{len(data) // 4}f", data))

    def count(self, name: str) -> int:
        return _U64.unpack(self._request(7, _text(name)))[0]

    def search(self, name: str, query: Iterable[float], top_k: int = 10, *,
               ef_search: int | None = None) -> list[SearchHit]:
        """Exact by default. Supply ef_search to use an available HNSW index."""
        ef = b"" if ef_search is None else _uint(ef_search)
        data = self._request(8 if ef_search is None else 9, _text(name),
                             _uint(top_k), ef, _vector(query))
        hits = []
        pos = 0
        while pos < len(data):
            length, = _U64.unpack_from(data, pos)
            pos += 8
            record_id = data[pos:pos + length].decode("utf-8")
            pos += length
            distance, = _F64.unpack_from(data, pos)
            pos += 8
            hits.append(SearchHit(record_id, distance))
        return hits

    def build_hnsw(self, name: str, *, m: int = 12, ef_construction: int = 200,
                   seed: int = 42) -> None:
        self._request(10, _text(name), _uint(m), _uint(ef_construction), _uint(seed))

    def has_hnsw(self, name: str) -> bool:
        return self._request(11, _text(name)) == b"\x01"

    def _now(self) -> int:
        return int(self._clock() * 1000)

    def checkpoint(self) -> None:
        """Compact the journal and permanently remove expired agent memories."""
        self._request(12, _uint(self._now()))

    def collection_count(self) -> int:
        return _U64.unpack(self._request(13))[0]

    def dot_product(self, a: Iterable[float], b: Iterable[float]) -> float:
        left = _vector(a)
        return _F64.unpack(self._request(14, _uint(len(left) // 4), left, _vector(b)))[0]

    def euclidean_distance(self, a: Iterable[float], b: Iterable[float]) -> float:
        left = _vector(a)
        return _F64.unpack(self._request(15, _uint(len(left) // 4), left, _vector(b)))[0]

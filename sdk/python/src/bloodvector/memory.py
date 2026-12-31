"""Scoped agent memories backed by the native BloodVector journal."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
import math
import re
import struct
import uuid
import zlib

from .client import BloodVector, BloodVectorError, _text, _uint, _vector


@dataclass(frozen=True, slots=True)
class MemoryHit:
    memory_id: str
    text: str
    score: float
    distance: float
    importance: float
    created_at: float
    expires_at: float | None
    metadata: dict[str, str]


def _offline(text: str) -> list[float]:
    """Deterministic lexical baseline. No model download or network."""
    tokens = re.findall(r"\w+", text.casefold()) or [text]
    vector = [0.0] * 512
    for token in tokens:
        vector[zlib.crc32(token.encode("utf-8")) % len(vector)] += 1.0
    return vector


def _tags(values: Mapping[str, str] | None) -> bytes:
    if values is None:
        return _uint(0)
    if not isinstance(values, Mapping):
        raise TypeError("metadata must be a mapping of strings to strings")
    return _uint(len(values)) + b"".join(_text(k) + _text(v) for k, v in values.items())


def _hits(data: bytes) -> list[MemoryHit]:
    pos = 0

    def unpack(fmt):
        nonlocal pos
        result = struct.unpack_from(fmt, data, pos)
        pos += struct.calcsize(fmt)
        return result

    def text():
        nonlocal pos
        size, = unpack("<Q")
        pos += size
        return data[pos-size:pos].decode("utf-8")

    results = []
    while pos < len(data):
        score, distance = unpack("<dd")
        key, body = text(), text()
        created, expires, importance, count = unpack("<QQdQ")
        tags = {text(): text() for _ in range(count)}
        results.append(MemoryHit(key, body, score, distance, importance, created / 1000,
                                 expires / 1000 if expires else None, tags))
    return results


class AgentMemory:
    """Share a BloodVector instance between scopes or open a dedicated path."""

    def __init__(self, agent_id: str, user_id: str, *, db: BloodVector | None = None,
                 path=None, embed: Callable[[str], Iterable[float]] | None = None,
                 model_id: str | None = None, clock: Callable[[], float] | None = None):
        if db is not None and path is not None:
            raise ValueError("provide either db or path")
        if model_id is None:
            model_id = getattr(embed, "model_id", None)
        if embed is None:
            if model_id is not None:
                raise ValueError("custom model_id requires an embedding callable")
            model_id = "bloodvector-lexical-v1"
            embed = _offline
        elif not callable(embed) or model_id == "bloodvector-lexical-v1":
            raise ValueError("provide a callable and a distinct model_id")
        for value in (agent_id, user_id, model_id):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("agent_id, user_id and model_id must be nonempty strings")
        self._scope = _text(agent_id) + _text(user_id) + _text(model_id)
        self._embed = embed
        self._owns_db = db is None
        if db is None:
            path = "./data" if path is None else path
            db = BloodVector(path) if clock is None else BloodVector(path, clock=clock)
        elif clock is not None and clock is not db._clock:
            # Checkpoints delete by the database clock, so expiry must use it too.
            raise ValueError("set clock on the shared BloodVector")
        self._db = db
        self._closed = False

    def _check(self):
        if self._closed:
            raise RuntimeError("AgentMemory is closed")

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self) -> None:
        self._closed = True
        if self._owns_db:
            self._db.close()

    @staticmethod
    def _clean(text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("expected nonempty text")
        return text.strip()

    def remember(self, text: str, *, metadata: Mapping[str, str] | None = None,
                 importance: float = 0.5, ttl_seconds: float | None = None) -> str:
        """Return a memory ID. Repeating active text and metadata preserves the first entry."""
        self._check()
        text = self._clean(text)
        if not 0 <= importance <= 1:
            raise ValueError("importance must be between zero and one")
        ttl = 0
        if ttl_seconds is not None:
            if not math.isfinite(ttl_seconds) or ttl_seconds <= 0:
                raise ValueError("ttl_seconds must be positive and finite")
            ttl = math.ceil(ttl_seconds * 1000)
        tags = _tags(metadata)
        vector = _vector(self._embed(text))
        now = self._db._now()
        return self._db._request(
            16, self._scope, _text(uuid.uuid4().hex), _text(text), _uint(now),
            _uint(now + ttl if ttl else 0), struct.pack("<d", importance), tags, vector
        ).decode("ascii")

    def recall(self, query: str, *, top_k: int = 5,
               filters: Mapping[str, str] | None = None) -> list[MemoryHit]:
        self._check()
        query = self._clean(query)
        limit = _uint(top_k)
        tags = _tags(filters)
        vector = _vector(self._embed(query))
        return _hits(self._db._request(17, self._scope, _uint(self._db._now()),
                                       limit, tags, vector))

    def checkpoint(self) -> None:
        """Compact the whole database, removing expired memories in every scope."""
        self._check()
        self._db.checkpoint()

    def forget(self, memory_id: str) -> bool:
        self._check()
        try:
            self._db._request(18, self._scope, _text(memory_id))
        except BloodVectorError as exc:
            if exc.code == "MissingRecord":
                return False
            raise
        return True

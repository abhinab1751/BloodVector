"""Shared result types for local and remote search."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearchHit:
    """A match ranked by ascending cosine distance, then record ID."""

    record_id: str
    distance: float
    version: int | None = None

"""Reproducible byte-key splits and sharding. Standard library only."""
from typing import NamedTuple

_MASK = (1 << 64) - 1
_PRIME = 1099511628211


class Assignment(NamedTuple):
    validation: bool
    shard: int


def _finish(h: int, domain: int) -> int:
    x = ((h ^ domain) * _PRIME) & _MASK
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & _MASK
    return x ^ (x >> 31)


def assign(key: bytes, seed: int = 0, validation_bp: int = 1000, shards: int = 1) -> Assignment:
    """Route a record or an explicit group ID. No text normalization is applied."""
    if not isinstance(key, bytes):
        raise TypeError("key must be bytes")
    if any(type(x) is not int for x in (seed, validation_bp, shards)):
        raise TypeError("routing parameters must be integers")
    if not (0 <= seed <= 0xFFFFFFFF and 0 <= validation_bp <= 10000 and 1 <= shards <= 65536):
        raise ValueError("routing parameter out of range")
    h = 14695981039346656037
    for byte in seed.to_bytes(4, "little"):
        h = ((h ^ byte) * _PRIME) & _MASK
    for byte in key:
        h = ((h ^ byte) * _PRIME) & _MASK
    return Assignment(_finish(h, 1) % 10000 < validation_bp, _finish(h, 2) % shards)

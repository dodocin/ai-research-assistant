"""Raw-file storage and content hashing.

The raw original is the one thing we can't regenerate, so it's saved untouched
and addressed by the sha256 of its bytes. The hash doubles as a de-duplication
key: the same file always lands at the same path and the same `content_hash`.
"""

import hashlib
from pathlib import Path


def compute_hash(data: bytes) -> str:
    """Return the sha256 hex digest of the given bytes."""
    return hashlib.sha256(data).hexdigest()


def store_raw(data: bytes, content_hash: str, storage_dir: Path, suffix: str = ".pdf") -> Path:
    """Write raw bytes under ``storage_dir/documents/<hash><suffix>`` and return the path.

    Writing is idempotent: re-storing identical bytes overwrites with the same
    content at the same path.
    """
    documents_dir = storage_dir / "documents"
    documents_dir.mkdir(parents=True, exist_ok=True)
    path = documents_dir / f"{content_hash}{suffix}"
    path.write_bytes(data)
    return path

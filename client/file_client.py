"""
Client-side file transfer logic -- reading files, chunking, hashing,
and reassembling received file chunks.
"""

import base64
import hashlib
import os

from shared.protocol import FILE_CHUNK_SIZE


def prepare_file(filepath: str) -> tuple[str, int, str, list[str]]:
    """
    Read a file and return (filename, size, sha256_hex, [base64_chunks]).
    """
    filepath = os.path.expanduser(filepath)
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    filesize = os.path.getsize(filepath)
    filename = os.path.basename(filepath)
    sha = hashlib.sha256()
    chunks: list[str] = []

    with open(filepath, "rb") as f:
        while True:
            block = f.read(FILE_CHUNK_SIZE)
            if not block:
                break
            sha.update(block)
            chunks.append(base64.b64encode(block).decode("ascii"))

    return filename, filesize, sha.hexdigest(), chunks


class FileReceiver:
    """Accumulates incoming file chunks and verifies integrity."""

    def __init__(self, filename: str, expected_size: int):
        self.filename = filename
        self.expected_size = expected_size
        self._chunks: dict[int, bytes] = {}

    def add_chunk(self, index: int, data_b64: str) -> None:
        self._chunks[index] = base64.b64decode(data_b64)

    def assemble(self) -> bytes:
        data = b""
        for i in sorted(self._chunks.keys()):
            data += self._chunks[i]
        return data

    def verify(self, expected_hash: str) -> bool:
        data = self.assemble()
        actual = hashlib.sha256(data).hexdigest()
        return actual == expected_hash

    def save(self, directory: str) -> str:
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, self.filename)
        # Avoid overwriting
        base, ext = os.path.splitext(path)
        counter = 1
        while os.path.exists(path):
            path = f"{base}_{counter}{ext}"
            counter += 1
        with open(path, "wb") as f:
            f.write(self.assemble())
        return path

"""Unit tests for file transfer logic (client-side preparation and integrity)."""

import base64
import hashlib
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "deps"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from client.file_client import prepare_file, FileReceiver
from shared.protocol import FILE_CHUNK_SIZE


class TestPrepareFile:
    def test_prepare_small_file(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as f:
            f.write(b"Hello, SecureChat!")
            path = f.name
        try:
            fname, size, checksum, chunks = prepare_file(path)
            assert fname.endswith(".txt")
            assert size == 18
            assert len(chunks) == 1
            assert checksum == hashlib.sha256(b"Hello, SecureChat!").hexdigest()
        finally:
            os.unlink(path)

    def test_prepare_larger_file(self):
        data = os.urandom(FILE_CHUNK_SIZE * 3 + 100)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".bin") as f:
            f.write(data)
            path = f.name
        try:
            fname, size, checksum, chunks = prepare_file(path)
            assert size == len(data)
            assert len(chunks) == 4  # 3 full + 1 partial
            assert checksum == hashlib.sha256(data).hexdigest()
        finally:
            os.unlink(path)

    def test_prepare_nonexistent_file(self):
        try:
            prepare_file("/nonexistent/file.txt")
            assert False, "Should have raised FileNotFoundError"
        except FileNotFoundError:
            pass


class TestFileReceiver:
    def test_receive_and_verify(self):
        original = b"Test data for file receiver"
        sha = hashlib.sha256(original).hexdigest()
        chunk_b64 = base64.b64encode(original).decode("ascii")

        receiver = FileReceiver("test.txt", len(original))
        receiver.add_chunk(0, chunk_b64)

        assert receiver.verify(sha) is True
        assert receiver.assemble() == original

    def test_verify_corrupted(self):
        original = b"Original content"
        sha = hashlib.sha256(original).hexdigest()

        receiver = FileReceiver("test.txt", len(original))
        receiver.add_chunk(0, base64.b64encode(b"Tampered!").decode("ascii"))

        assert receiver.verify(sha) is False

    def test_multi_chunk_assembly(self):
        chunk1 = b"AAAA"
        chunk2 = b"BBBB"
        chunk3 = b"CC"
        full = chunk1 + chunk2 + chunk3
        sha = hashlib.sha256(full).hexdigest()

        receiver = FileReceiver("multi.bin", len(full))
        receiver.add_chunk(0, base64.b64encode(chunk1).decode())
        receiver.add_chunk(2, base64.b64encode(chunk3).decode())
        receiver.add_chunk(1, base64.b64encode(chunk2).decode())  # out of order

        assert receiver.verify(sha) is True
        assert receiver.assemble() == full

    def test_save(self):
        data = b"Save me!"
        receiver = FileReceiver("saved.txt", len(data))
        receiver.add_chunk(0, base64.b64encode(data).decode())

        with tempfile.TemporaryDirectory() as tmpdir:
            path = receiver.save(tmpdir)
            assert os.path.exists(path)
            with open(path, "rb") as f:
                assert f.read() == data

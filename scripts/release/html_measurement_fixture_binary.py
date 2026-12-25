from __future__ import annotations

import tempfile
import unittest
from pathlib import Path


class BinaryFixture(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.binary = self.root / "binary"
        self.binary.write_bytes(b"unit binary source")
        self.frozen = self.root / "frozen/binary"

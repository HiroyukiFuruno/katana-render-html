from __future__ import annotations

import unittest

from html_epoch_capacity import CapacityTest
from html_epoch_projection import ProjectionTest
from html_epoch_system_worker import SystemWorkerTest
from html_epoch_transport import TransportTest

__all__ = ("CapacityTest", "SystemWorkerTest", "TransportTest", "ProjectionTest",)


if __name__ == "__main__":
    unittest.main()

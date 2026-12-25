from __future__ import annotations

import unittest

from html_measurement_retained_candidates import RetainedCandidatesTest
from html_measurement_retained_cleanup import RetainedCleanupTest
from html_measurement_retained_output import RetainedOutputTest
from html_measurement_retained_sources import RetainedSourcesTest

__all__ = (
    "RetainedCandidatesTest",
    "RetainedSourcesTest",
    "RetainedCleanupTest",
    "RetainedOutputTest",
)


if __name__ == "__main__":
    unittest.main()

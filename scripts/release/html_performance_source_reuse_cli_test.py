from __future__ import annotations

import unittest

from html_measurement_reuse_eligibility import ReuseEligibilityTest
from html_measurement_reuse_query import ReuseQueryTest
from html_measurement_reuse_reassessment import ReuseReassessmentTest
from html_measurement_reuse_request import ReuseRequestTest

__all__ = (
    "ReuseRequestTest",
    "ReuseEligibilityTest",
    "ReuseReassessmentTest",
    "ReuseQueryTest",
)


if __name__ == "__main__":
    unittest.main()

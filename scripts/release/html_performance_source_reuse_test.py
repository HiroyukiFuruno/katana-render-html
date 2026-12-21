from __future__ import annotations

import unittest

from html_reuse_artifacts import ArtifactReuseTest
from html_reuse_binary import SameBinaryReuseTest
from html_reuse_controller import HistoricalControllerTest
from html_reuse_environment import EnvironmentReuseTest
from html_reuse_html_release import HtmlReleaseReuseTest
from html_reuse_launcher import LauncherReuseTest
from html_reuse_parser import ParserReuseTest
from html_reuse_program_inventory import ProgramInventoryTest
from html_reuse_program_migration import ProgramMigrationTest
from html_reuse_publication import PublicationGateSourceReuseTest
from html_reuse_repository import RepositoryReuseTest
from html_reuse_scroll_policy import ZeroScrollPolicyTransitionTest
from html_reuse_tooling import ReleaseToolingReuseTest

__all__ = (
    "PublicationGateSourceReuseTest",
    "ZeroScrollPolicyTransitionTest",
    "ParserReuseTest",
    "SameBinaryReuseTest",
    "ProgramMigrationTest",
    "HistoricalControllerTest",
    "LauncherReuseTest",
    "EnvironmentReuseTest",
    "ProgramInventoryTest",
    "RepositoryReuseTest",
    "ArtifactReuseTest",
    "HtmlReleaseReuseTest",
    "ReleaseToolingReuseTest",
)


if __name__ == "__main__":
    unittest.main()

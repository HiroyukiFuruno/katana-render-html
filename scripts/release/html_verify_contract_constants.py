from __future__ import annotations

VIEWPORTS = ((1280, 900), (960, 720), (620, 900))
LOCK_SHA = "b84ea897d4445d1760a53fe96bb267d183d34f0d0aa96aa183f049a69a28e64f"
SOURCE_KEYS = ("inventoryDigest", "head", "index", "files", "trackedPaths", "untrackedPaths", "missingTrackedPaths")
ENDPOINT_FLAGS = ("sourceBeforeEqualsEnd", "inputsBeforeEqualsEnd", "registryBeforeEqualsEnd", "cacheBeforeEqualsEnd", "cacheUnionBeforeEqualsEnd", "cacheUnionScopeRestored", "configBeforeEqualsEnd", "preferenceBeforeEqualsEnd", "toolContextBeforeEqualsEnd")
HARNESS_ROOT = "scripts/html/performance-harness/"
DEFAULT_BASELINE_ARM_ID = "baseline-0.4.23"
REFERENCE_PARENT_ARM_ID = "reference-parent-371274ed"
NON_COMPARABLE_BASELINE_FRAGMENT_FAILURES = {
    "navigation/top/1280x900@1": "#a",
    "navigation/top/960x720@1": "#a",
    "navigation/top/620x900@1": "#a",
    "navigation/middle/1280x900@1": "#b",
    "navigation/middle/960x720@1": "#b",
    "navigation/middle/620x900@1": "#b",
    "navigation/bottom/1280x900@1": "#c",
    "navigation/bottom/960x720@1": "#c",
    "navigation/bottom/620x900@1": "#c",
    "navigation/all-toc-links/1280x900@1": "#a",
    "navigation/all-toc-links/960x720@1": "#a",
    "navigation/all-toc-links/620x900@1": "#a",
}


class PendingEvidence(ValueError):
    pass

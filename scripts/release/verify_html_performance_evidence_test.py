"""公開性能検査のテストを検証対象ごとに集約する。"""
import unittest

from html_verification_acquisition import AcquisitionTest as AcquisitionTest
from html_verification_artifact_inputs import ArtifactInputsTest as ArtifactInputsTest
from html_verification_authenticated_inputs import (
    AuthenticatedInputsTest as AuthenticatedInputsTest,
)
from html_verification_baseline_contract import (
    BaselineContractTest as BaselineContractTest,
)
from html_verification_baseline_evidence import (
    BaselineEvidenceTest as BaselineEvidenceTest,
)
from html_verification_baseline_failure import (
    BaselineFailureTest as BaselineFailureTest,
)
from html_verification_batch_lifetime import BatchLifetimeTest as BatchLifetimeTest
from html_verification_build_history import BuildHistoryTest as BuildHistoryTest
from html_verification_build_launcher import BuildLauncherTest as BuildLauncherTest
from html_verification_bundle_paths import BundlePathsTest as BundlePathsTest
from html_verification_capacity_receipt import (
    CapacityReceiptTest as CapacityReceiptTest,
)
from html_verification_catalog_capture import CatalogCaptureTest as CatalogCaptureTest
from html_verification_change_review import ChangeReviewTest as ChangeReviewTest
from html_verification_committed_blobs import CommittedBlobsTest as CommittedBlobsTest
from html_verification_epoch_origin import EpochOriginTest as EpochOriginTest
from html_verification_fixed_source import FixedSourceTest as FixedSourceTest
from html_verification_harness_lock import (
    PerformanceEvidenceTest as PerformanceEvidenceTest,
)
from html_verification_historical_runtime import (
    HistoricalRuntimeTest as HistoricalRuntimeTest,
)
from html_verification_json_admission import JsonAdmissionTest as JsonAdmissionTest
from html_verification_json_structure import JsonStructureTest as JsonStructureTest
from html_verification_live_programs import LiveProgramsTest as LiveProgramsTest
from html_verification_measurement_samples import (
    MeasurementSamplesTest as MeasurementSamplesTest,
)
from html_verification_memory_cli import MemoryCliTest as MemoryCliTest
from html_verification_memory_exceptions import (
    MemoryExceptionsTest as MemoryExceptionsTest,
)
from html_verification_memory_reassessment import (
    MemoryReassessmentTest as MemoryReassessmentTest,
)
from html_verification_mutation_delivery import (
    MutationDeliveryTest as MutationDeliveryTest,
)
from html_verification_navigation import NavigationTest as NavigationTest
from html_verification_operation_acceptance import (
    OperationAcceptanceTest as OperationAcceptanceTest,
)
from html_verification_parsed_facts import ParsedFactsTest as ParsedFactsTest
from html_verification_partial_epoch import PartialEpochTest as PartialEpochTest
from html_verification_pointer_delivery import (
    PointerDeliveryTest as PointerDeliveryTest,
)
from html_verification_policy_integrity import (
    PolicyIntegrityTest as PolicyIntegrityTest,
)
from html_verification_producer_acceptance import (
    ProducerAcceptanceTest as ProducerAcceptanceTest,
)
from html_verification_program_authentication import (
    ProgramAuthenticationTest as ProgramAuthenticationTest,
)
from html_verification_program_cache import ProgramCacheTest as ProgramCacheTest
from html_verification_program_comparison import (
    ProgramComparisonTest as ProgramComparisonTest,
)
from html_verification_program_locks import ProgramLocksTest as ProgramLocksTest
from html_verification_program_origin import ProgramOriginTest as ProgramOriginTest
from html_verification_reassessment import ReassessmentTest as ReassessmentTest
from html_verification_release_exception import (
    ReleaseExceptionTest as ReleaseExceptionTest,
)
from html_verification_remote_acceptance import (
    RemoteAcceptanceTest as RemoteAcceptanceTest,
)
from html_verification_remote_build import RemoteBuildTest as RemoteBuildTest
from html_verification_report_summary import ReportSummaryTest as ReportSummaryTest
from html_verification_request_provenance import (
    RequestProvenanceTest as RequestProvenanceTest,
)
from html_verification_reuse_identity import ReuseIdentityTest as ReuseIdentityTest
from html_verification_runtime_receipts import (
    RuntimeReceiptsTest as RuntimeReceiptsTest,
)
from html_verification_same_binary import SameBinaryTest as SameBinaryTest
from html_verification_script_events import ScriptEventsTest as ScriptEventsTest
from html_verification_scroll_time import ScrollTimeTest as ScrollTimeTest
from html_verification_source_contract import SourceContractTest as SourceContractTest
from html_verification_source_integrity import (
    SourceIntegrityTest as SourceIntegrityTest,
)
from html_verification_timer_delivery import TimerDeliveryTest as TimerDeliveryTest

if __name__ == "__main__":
    unittest.main()

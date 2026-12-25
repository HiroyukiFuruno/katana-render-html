"""性能producerのruntime同期preflightと失敗伝播を検証する単体契約。"""
from __future__ import annotations

import unittest

from html_measurement_acceptance import AcceptanceTest
from html_measurement_arm_identity import ArmIdentityTest
from html_measurement_artifact_identity import ArtifactIdentityTest
from html_measurement_attempt_record import AttemptRecordTest
from html_measurement_batch_reader import BatchReaderTest
from html_measurement_batch_request import BatchRequestTest
from html_measurement_budget import BudgetTest
from html_measurement_build_configuration import BuildConfigurationTest
from html_measurement_build_history import BuildHistoryTest
from html_measurement_build_resume import BuildResumeTest
from html_measurement_bundle_atomicity import BundleAtomicityTest
from html_measurement_bundle_modes import BundleModesTest
from html_measurement_bundle_receipt import BundleReceiptTest
from html_measurement_capacity_guard import CapacityGuardTest
from html_measurement_capture_preflight import CapturePreflightTest
from html_measurement_capture_resume import CaptureResumeTest
from html_measurement_catalog import CatalogTest
from html_measurement_catalog_action import CatalogActionTest
from html_measurement_cli_locks import CliLocksTest
from html_measurement_clone_integrity import CloneIntegrityTest
from html_measurement_closed_inputs import ClosedInputsTest
from html_measurement_comparison import ComparisonTest
from html_measurement_completion import CompletionTest
from html_measurement_cpu_exhaustion import CpuExhaustionTest
from html_measurement_cpu_observation import CpuObservationTest
from html_measurement_cpu_resume import CpuResumeTest
from html_measurement_descriptor import DescriptorTest
from html_measurement_detached import DetachedTest
from html_measurement_diagnostic import DiagnosticTest
from html_measurement_empty_resume import EmptyResumeTest
from html_measurement_epoch import EpochTest
from html_measurement_execution_proof import ExecutionProofTest
from html_measurement_failed_receipt import FailedReceiptTest
from html_measurement_fixed_reference import FixedReferenceTest
from html_measurement_fixed_resume import FixedResumeTest
from html_measurement_fragment import FragmentTest
from html_measurement_freeze import FreezeTest
from html_measurement_frozen_arm import FrozenArmTest
from html_measurement_git_cache import GitCacheTest
from html_measurement_incomplete_pair import IncompletePairTest
from html_measurement_json import JsonTest
from html_measurement_live_inputs import LiveInputsTest
from html_measurement_manifest_request import ManifestRequestTest
from html_measurement_metadata import MetadataTest
from html_measurement_native_exit import NativeExitTest
from html_measurement_native_interrupt import NativeInterruptTest
from html_measurement_origin import OriginTest
from html_measurement_owner_lock import OwnerLockTest
from html_measurement_pair_reports import PairReportsTest
from html_measurement_plan_resume import PlanResumeTest
from html_measurement_planned_inputs import PlannedInputsTest
from html_measurement_preflight_order import PreflightOrderTest
from html_measurement_privacy import PrivacyTest
from html_measurement_process_closure import ProcessClosureTest
from html_measurement_process_failure import ProcessFailureTest
from html_measurement_process_input import ProcessInputTest
from html_measurement_program_blobs import ProgramBlobsTest
from html_measurement_proof import ProofTest
from html_measurement_protected_registry import ProtectedRegistryTest
from html_measurement_quiet_window import QuietWindowTest
from html_measurement_raw_ownership import RawOwnershipTest
from html_measurement_reference_admission import ReferenceAdmissionTest
from html_measurement_reference_replay import ReferenceReplayTest
from html_measurement_rejected_attempt import RejectedAttemptTest
from html_measurement_rejection_replay import RejectionReplayTest
from html_measurement_resume_boundary import ResumeBoundaryTest
from html_measurement_resume_budget import ResumeBudgetTest
from html_measurement_retention import RetentionTest
from html_measurement_runtime_guard import RuntimeGuardTest
from html_measurement_seal_failure import SealFailureTest
from html_measurement_selection import SelectionTest
from html_measurement_snapshot_resume import SnapshotResumeTest
from html_measurement_source_resume import SourceResumeTest
from html_measurement_transport_closure import TransportClosureTest
from html_measurement_transport_inputs import TransportInputsTest
from html_measurement_worker_controls import WorkerControlsTest
from html_measurement_worker_refusal import WorkerRefusalTest
from html_measurement_worker_start import WorkerStartTest

__all__ = (
    "CatalogTest",
    "ManifestRequestTest",
    "SelectionTest",
    "BatchRequestTest",
    "OriginTest",
    "ResumeBudgetTest",
    "ReferenceAdmissionTest",
    "ArmIdentityTest",
    "ReferenceReplayTest",
    "CliLocksTest",
    "CatalogActionTest",
    "BundleAtomicityTest",
    "ProgramBlobsTest",
    "BundleReceiptTest",
    "BundleModesTest",
    "CloneIntegrityTest",
    "LiveInputsTest",
    "BudgetTest",
    "CompletionTest",
    "FixedResumeTest",
    "CpuResumeTest",
    "PlanResumeTest",
    "SourceResumeTest",
    "CaptureResumeTest",
    "SnapshotResumeTest",
    "BuildResumeTest",
    "EmptyResumeTest",
    "PlannedInputsTest",
    "PreflightOrderTest",
    "FailedReceiptTest",
    "SealFailureTest",
    "DiagnosticTest",
    "BatchReaderTest",
    "RejectionReplayTest",
    "ClosedInputsTest",
    "RejectedAttemptTest",
    "ComparisonTest",
    "RetentionTest",
    "AcceptanceTest",
    "CapturePreflightTest",
    "RuntimeGuardTest",
    "PrivacyTest",
    "EpochTest",
    "ExecutionProofTest",
    "TransportInputsTest",
    "TransportClosureTest",
    "ResumeBoundaryTest",
    "CpuObservationTest",
    "CpuExhaustionTest",
    "WorkerRefusalTest",
    "PairReportsTest",
    "FragmentTest",
    "WorkerControlsTest",
    "IncompletePairTest",
    "FixedReferenceTest",
    "AttemptRecordTest",
    "WorkerStartTest",
    "QuietWindowTest",
    "CapacityGuardTest",
    "ProtectedRegistryTest",
    "BuildHistoryTest",
    "BuildConfigurationTest",
    "MetadataTest",
    "ArtifactIdentityTest",
    "ProofTest",
    "JsonTest",
    "FreezeTest",
    "FrozenArmTest",
    "NativeExitTest",
    "NativeInterruptTest",
    "ProcessInputTest",
    "GitCacheTest",
    "ProcessFailureTest",
    "DescriptorTest",
    "DetachedTest",
    "RawOwnershipTest",
    "ProcessClosureTest",
    "OwnerLockTest",
)


if __name__ == "__main__":
    unittest.main()

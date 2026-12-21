from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from shared_native_process import process_proof


@unittest.skipUnless(os.name == "posix", "POSIX ownership boundary unit only")
class DescriptorTest(unittest.TestCase):
    def test_worker_native_fd_projection_keeps_environment_values_private(self) -> None:
        marker = "synthetic-private-retention-marker-2b87"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            environment = {"PATH": os.environ["PATH"], "KRR_UNIT_SECRET": marker,
                           **{key: "synthetic" for key in typed_producer.WORKER_METADATA_KEYS}}
            lifecycles: list[Path] = []
            runtime: list[gate.JsonObject] = []
            result = typed_producer._measurement_command(
                [str(Path(sys.executable).resolve()), "-c", "pass"], role="worker", cwd=root,
                env=environment, log_directory=root / "logs", native_attempt_token="f" * 64,
                lifecycle_sink=lifecycles.append, runtime_execution_sink=runtime.append,
            )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(len(lifecycles), 1)
            self.assertEqual(len(runtime), 1)
            raw = lifecycles[0].read_bytes()
            self.assertNotIn(marker.encode(), raw)
            lifecycle = gate.read_json(lifecycles[0])
            closure = gate._object(lifecycle["nativeRawFdClosure"], "native closure")
            self.assertEqual(closure["schema"], "krr-native-raw-fd-closure-v2")
            self.assertNotIn("environment", closure)
            self.assertEqual(closure["environmentProjection"],
                             typed_producer._worker_environment_projection(environment))
            self.assertEqual(closure["environmentSha256"], runtime[0]["actualEnvironmentSha256"])
            raw_refs = gate._objects(lifecycle["raw"], "worker raw")
            raw_refs.extend(gate._object(closure[key], "observer raw") for key in ("stdout", "stderr"))
            for ref in raw_refs:
                self.assertNotIn(marker.encode(), Path(gate._text(ref["path"], "raw path")).read_bytes())

    def test_txt_mapping_without_access_is_read_only_but_writable_controls_remain_holders(self) -> None:
        identity = (0x1000010, 833523274)

        def record(descriptor: str, access: str | None, inode: int = identity[1]) -> bytes:
            fields = ["p40633", "g40633", f"f{descriptor}"]
            if access is not None:
                fields.append(f"a{access}")
            fields.extend(["tREG", f"D{identity[0]:x}", f"i{inode}"])
            return ("\n".join(fields) + "\n").encode("ascii")

        text = record("txt", " ")
        writable = record("3", "w")
        used = record("4", "u")
        unknown = record("5", None)
        for raw in (text, record("txt", ""), record("3", "r")):
            self.assertEqual(process_proof._writable_raw_holders(raw, [identity]), [])
        for raw in (writable, used, unknown, record("5", " "), record("txt", None)):
            holders = process_proof._writable_raw_holders(raw, [identity])
            self.assertEqual(len(holders), 1)

        with self.assertRaisesRegex(ValueError, "raw FD observer identity differs"):
            process_proof._writable_raw_holders(record("txt", "", inode=identity[1] + 1), [identity])

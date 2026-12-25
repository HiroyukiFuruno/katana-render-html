from __future__ import annotations

import os
import signal
import sys
import tempfile
import unittest
from pathlib import Path

import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate


@unittest.skipUnless(os.name == "posix", "POSIX ownership boundary unit only")
class DetachedTest(unittest.TestCase):
    def test_escaped_session_holding_raw_is_failed_without_signalling_unknown_pid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            marker = root / "owned-test-child.json"
            child = ("import os,json,time;from pathlib import Path;"
                     f"Path({str(marker)!r}).write_text(json.dumps({{'pid':os.getpid(),'group':os.getpgrp()}}));"
                     "time.sleep(30)")
            parent = ("import subprocess,sys,time;from pathlib import Path;"
                      f"subprocess.Popen([sys.executable,'-c',{child!r}],start_new_session=True);"
                      f"p=Path({str(marker)!r});deadline=time.monotonic()+3\n"
                      "while not p.exists():\n"
                      " if time.monotonic()>=deadline:raise RuntimeError('controlled child marker timeout')\n"
                      " time.sleep(0.01)\n")
            pid: int | None = None
            try:
                with self.assertRaisesRegex(RuntimeError, "unknown writable holders"):
                    typed_producer.observe_native_cli_command([sys.executable, "-c", parent],
                        role="tool-query", cwd=root, env={"PATH": os.environ["PATH"]},
                        log_directory=root / "logs", attempt_token="c" * 64, label="probe-1-unit")
                pid = gate._integer(gate.read_json(marker)["pid"], "controlled child pid")
                os.kill(pid, 0)
                lifecycle = gate.read_json(next((root / "logs").glob("tool-query-*/lifecycle.json")))
                self.assertTrue(lifecycle["groupClosed"])
                self.assertFalse(lifecycle["rawFdsClosed"])
                self.assertFalse(lifecycle["descendantClosureProved"])
                self.assertIn("unknown writable holders", str(lifecycle["failure"]))
                self.assertIn("unknown writable holders", str(lifecycle["cleanupFailure"]))
                closure = gate._object(lifecycle["nativeRawFdClosure"], "native closure")
                self.assertIn(pid, [gate._object(row, "holder")["pid"] for row in gate._array(closure["holders"], "holders")])
            finally:
                if pid is None and marker.exists():
                    pid = gate._integer(gate.read_json(marker)["pid"], "controlled child pid")
                if pid is not None:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def test_native_same_group_descendant_is_closed_before_raw_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            evidence = typed_producer.observe_native_cli_command(
                [sys.executable, str(Path(__file__).with_name("html_measurement_child.py").resolve()), "--lifecycle-fixture", "parent"],
                role="tool-query", cwd=root, env={"PATH": os.environ["PATH"]},
                log_directory=root / "logs", attempt_token="d" * 64, label="probe-1-unit")
            lifecycle = gate.read_json(Path(gate._text(evidence.lifecycle["path"], "lifecycle")))
            self.assertTrue(lifecycle["rawFdsClosed"])
            self.assertEqual(gate._object(lifecycle["nativeRawFdClosure"], "closure")["holders"], [])

    def test_actual_hook_binds_closed_raw_pid_and_environment(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            environment = {"PATH": os.environ["PATH"], "KRR_UNIT_VALUE": "opaque unit value"}
            evidence = typed_producer.observe_native_cli_command(
                [sys.executable, "-c", "import os;os.write(1,b'raw out');os.write(2,b'raw err')"],
                role="tool-query", cwd=root, env=environment, log_directory=root / "logs",
                attempt_token="a" * 64, label="probe-1-unit",
            )
            record = evidence.observation
            lifecycle = gate.read_json(Path(gate._text(evidence.lifecycle["path"], "lifecycle")))
            self.assertEqual(record["environment"], environment)
            self.assertEqual(record["pid"], gate._object(lifecycle["identity"], "identity")["pid"])
            self.assertIs(record["reaped"], True)
            self.assertEqual(record["errors"], [])
            self.assertEqual(record["attemptToken"], "a" * 64)
            self.assertGreaterEqual(int(str(record["endedNs"])), int(str(record["startedNs"])))
            for key, expected in (("stdout", b"raw out"), ("stderr", b"raw err")):
                pin = gate._object(record[key], key)
                self.assertEqual(Path(gate._text(pin["path"], key)).read_bytes(), expected)
                self.assertEqual(pin["size"], len(expected))

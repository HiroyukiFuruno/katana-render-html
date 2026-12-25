from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
import unittest
from collections.abc import Mapping
from pathlib import Path
from typing import BinaryIO
from unittest.mock import patch

import produce_html_performance_evidence as typed_producer
import verify_html_performance_evidence as gate
from html_measurement_fixture_lifecycle import LifecycleFixture
from shared_native_process import process_proof


@unittest.skipUnless(os.name == "posix", "actual POSIX lifecycle only")
class NativeInterruptTest(LifecycleFixture):
    def test_actual_timeout_terminates_term_ignoring_child_and_preserves_raw(self) -> None:
        limits = dict(process_proof.MEASUREMENT_LIMITS)
        limits["worker"] = 0.5
        ready = self.logs.parent / "measurement-fixture.ready"
        fixture = (
            "import os, signal, sys, time\n"
            "from pathlib import Path\n"
            "time.sleep(0.6)\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "os.write(1, b'fixture stdout\\n')\n"
            "os.write(2, b'fixture stderr\\n')\n"
            "Path(sys.argv[1]).touch()\n"
            "time.sleep(30)\n"
        )
        real_popen = subprocess.Popen

        def spawn_ready(
            args: list[str], *, cwd: Path | None, env: Mapping[str, str] | None, stdin: int | BinaryIO,
            stdout: BinaryIO, stderr: BinaryIO, start_new_session: bool,
        ) -> subprocess.Popen[bytes]:
            child = real_popen(args, cwd=cwd, env=env, stdin=stdin, stdout=stdout, stderr=stderr,
                               start_new_session=start_new_session)
            ready_deadline = time.monotonic() + 5
            while not ready.is_file():
                if child.poll() is not None:
                    self.fail("measurement fixture exited before producing its output")
                if time.monotonic() >= ready_deadline:
                    child.kill()
                    child.wait(timeout=1)
                    self.fail("measurement fixture did not become ready")
                time.sleep(0.01)
            return child

        # 同じ子の出力とシグナル登録を確認してから、実際のtimeout判定へ進める。
        with (patch.object(process_proof, "MEASUREMENT_LIMITS", limits),
              patch.object(process_proof.subprocess, "Popen", side_effect=spawn_ready)):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                typed_producer._measurement_command(
                    [sys.executable, "-c", fixture, str(ready)],
                    role="worker", log_directory=self.logs,
                )
        self.assertTrue(ready.is_file())
        self.assertIn(b"fixture stdout", typed_producer._bytes(caught.exception.output, "stdout"))
        self.assertIn(b"fixture stderr", typed_producer._bytes(caught.exception.stderr, "stderr"))
        self.assertIn("TimeoutExpired", gate._text(self.evidence()["failure"], "failure"))

    def test_actual_interrupt_closes_child_before_propagation(self) -> None:
        timer = threading.Timer(0.5, os.kill, args=(os.getpid(), signal.SIGINT))
        timer.start()
        try:
            with self.assertRaises(KeyboardInterrupt):
                self.invoke("wait")
        finally:
            timer.cancel()
            timer.join(timeout=1)
        self.assertIn("KeyboardInterrupt", gate._text(self.evidence()["failure"], "failure"))

    def test_native_cleanup_interrupt_is_deferred_until_raw_closure(self) -> None:
        with self.assertRaises(KeyboardInterrupt):
            self.invoke("interrupt-parent-on-term", native=True)
        evidence = self.evidence()
        self.assertIn("KeyboardInterrupt", gate._text(evidence["failure"], "failure"))
        self.assertTrue(evidence["rawFdsClosed"])
        closure = gate._object(evidence["nativeRawFdClosure"], "native closure")
        self.assertEqual(gate._array(closure["holders"], "raw holders"), [])

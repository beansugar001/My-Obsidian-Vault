"""Regression checks use process and waveform fixtures only."""

from contextlib import redirect_stdout
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import analyze_boot_trace as trace
import run_boot_marker as marker

XPACK = "D:/project/tools/xpack-openocd-0.12.0-7/bin/openocd.exe"
CAPTURE = 'source {C:/Users/24796/Documents/组/CY63300_内存安全首轮/stm32_boot_capture.tcl}'


def process(path=XPACK, command=CAPTURE, name="openocd.exe"):
    return {"ProcessId": 123, "Name": name, "ExecutablePath": path, "CommandLine": command}


class ProbeGuardTests(unittest.TestCase):
    def run_guard(self, snapshot, allow=True):
        reply = subprocess.CompletedProcess([], 0, stdout=json.dumps(snapshot))
        with patch.object(marker.subprocess, "run", return_value=reply) as call, redirect_stdout(io.StringIO()):
            marker.require_probe_idle(allow_stm32_capture=allow)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(call.call_args.args[0][0], "powershell")

    def test_empty_is_idle(self):
        for allow in (True, False):
            with self.subTest(allow=allow):
                self.run_guard([], allow)

    def test_known_stm32_collectors_allowed(self):
        for item in (
            process(),
            process(command='openocd.exe -f interface/stlink.cfg -f target/stm32f1x.cfg'),
            process(path=XPACK.upper().replace("/", "\\"), command=CAPTURE.upper()),
            process(command='source {D:/capture/stm32_boot_capture.tcl}'),
        ):
            with self.subTest(process=item):
                self.run_guard([item])
        self.run_guard(process())

    def test_conflicts_rejected(self):
        cases = (
            process(path="D:/project/tools/tinyriscv-master/tools/openocd/openocd.exe"),
            process(command="-f interface/cmsis-dap.cfg " + CAPTURE),
            process(command="-c interface cmsis_dap " + CAPTURE),
            process(command="-f bbx_v76a_100k.cfg -f interface/stlink.cfg"),
            process(command="-f CY63300.cfg -f interface/stlink.cfg"),
            process(command="-f D:/targets/CY63300.tcl " + CAPTURE),
            process(command="-f interface/jlink.cfg"),
            process(path="D:/unknown/openocd.exe"),
            process(path=None),
            process(command=None),
            process(command="source {D:/not_stm32_boot_capture.tcl}"),
            process(name="pyocd.exe"),
            process(name="probe-rs.exe"),
            process(name="riscv-none-embed-gdb.exe"),
        )
        for item in cases:
            with self.subTest(process=item), self.assertRaises(RuntimeError):
                self.run_guard([item])
        with self.assertRaises(RuntimeError):
            self.run_guard([process(), process(path="D:/unknown/openocd.exe")])

    def test_serial_mode_rejects_known_stm32(self):
        with self.assertRaises(RuntimeError):
            self.run_guard([process()], False)

    def test_snapshot_errors_fail_closed(self):
        for data in ("not JSON", "null", "true", "[null]"):
            with self.subTest(data=data), patch.object(
                marker.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=data)
            ), redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):
                marker.require_probe_idle(True)
        for error in (OSError("unavailable"), subprocess.TimeoutExpired("powershell", 20),
                      subprocess.CalledProcessError(1, "powershell")):
            with self.subTest(error=error), patch.object(
                marker.subprocess, "run", side_effect=error
            ), self.assertRaises(RuntimeError):
                marker.require_probe_idle(True)

    def test_both_parallel_branches_stop_before_launch(self):
        for action in ("no_reset_control", "assert_srst"):
            with (
                self.subTest(action=action),
                patch.object(sys, "argv", ["runner", action, "build", "run"]),
                patch.object(marker, "verified", return_value=(bytes(512), 0x114)),
                patch.object(marker.cold, "existing_run", return_value=(Path("run"), None, None, None)),
                patch.object(Path, "is_file", return_value=True),
                patch.object(marker, "require_probe_idle", side_effect=RuntimeError("conflict")) as guard,
                patch.object(marker.cold.board, "run_ocd") as launch,
            ):
                with self.assertRaisesRegex(RuntimeError, "conflict"):
                    marker.main()
                guard.assert_called_once_with(allow_stm32_capture=True)
                launch.assert_not_called()


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(self.temp.cleanup)
        self.log = Path(self.temp.name) / "openocd.log"
        self.high = [(4000, 1)] * 25
        # 20 samples at 50 ms spacing span exactly 0.95 seconds.
        self.low = [(4000, 0)] * 20
        self.pair = self.high + self.low + self.high + self.low + self.high

    def analyze(self, samples, stage, complete=True):
        start = datetime(2026, 11, 30, 15, 0, 0)
        lines = [
            f"{start + timedelta(milliseconds=50*i):%Y-%m-%d %H:%M:%S.%f} "
            f"BOOT_SAMPLE {i:04d} RAW={raw:04d} PB8={pin}"
            for i, (raw, pin) in enumerate(samples, 1)
        ]
        if complete:
            lines.append("ADC_COMPLETE STM32_CONFIG_RESTORED")
        self.log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return trace.analyze(self.log, stage)

    def test_short_delay_cold_manual_srst(self):
        for stage in ("cold", "manual", "srst"):
            samples = ([(0, 0)] * 60 if stage == "cold" else []) + self.pair
            with self.subTest(stage=stage):
                result = self.analyze(samples, stage)
                self.assertEqual(result["status"], "PASS")
                self.assertEqual(len(result["pulses"]), 2)
                for pulse in result["pulses"]:
                    self.assertAlmostEqual(pulse["sampled_width_seconds"], 0.95)

    def test_no_reset_stays_high(self):
        self.assertEqual(self.analyze(self.high * 4, "no_reset_control")["status"], "PASS")

    def test_existing_negative_controls(self):
        for samples, stage in (
            (self.low + self.high * 4, "no_reset_control"),
            (self.pair + [(4000, 0)] + self.high, "manual"),
            (self.high + self.low + self.high, "manual"),
            (self.pair[:-10] + self.low, "srst"),
        ):
            with self.subTest(stage=stage, samples=len(samples)):
                self.assertEqual(self.analyze(samples, stage)["status"], "MARKER_NOT_CONFIRMED")

    def test_invalid_capture_controls(self):
        for samples, stage, complete in (
            ([(0, 0)] + self.pair, "manual", True),
            (self.pair, "cold", True),
            (self.pair, "manual", False),
        ):
            with self.subTest(stage=stage, complete=complete), self.assertRaises(ValueError):
                self.analyze(samples, stage, complete)

    def test_invalid_cli_still_saves_result(self):
        self.analyze(self.pair, "manual")
        with (
            patch.object(sys, "argv", ["analyze", str(self.log), "cold"]),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as stopped,
        ):
            trace.main()
        self.assertEqual(stopped.exception.code, 1)
        self.assertEqual(json.loads((self.log.parent / "trace_result.json").read_text())["status"], "INVALID_CAPTURE")


if __name__ == "__main__":
    unittest.main(verbosity=2)

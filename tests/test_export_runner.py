"""Tests for export_runner. Only the fixture stub is ever executed, never cadforge."""

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import export_runner

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "fake_cadforge_export.py"
STALL_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "fake_cadforge_stall.py"


class BuildArgvTests(unittest.TestCase):
    def test_minimal_argv(self):
        argv = export_runner.build_argv("/venv/bin/python", "/repos/proj", "cfg-a")
        self.assertEqual(
            argv, ["/venv/bin/python", "-m", "cadforge.export", "/repos/proj", "cfg-a"]
        )

    def test_test_fit_and_out_appended_only_when_requested(self):
        argv = export_runner.build_argv(
            "/venv/bin/python", "/repos/proj", "cfg-a", test_fit=True, out_dir="/tmp/out"
        )
        self.assertEqual(
            argv,
            [
                "/venv/bin/python",
                "-m",
                "cadforge.export",
                "/repos/proj",
                "cfg-a",
                "--test-fit",
                "--out",
                "/tmp/out",
            ],
        )

    def test_argv_order_venv_then_m(self):
        """M2 kill: if venv and '-m' swap positions, the first two elements change."""
        argv = export_runner.build_argv("/venv/bin/python", "/repos/proj", "cfg-a")
        self.assertEqual(argv[:2], ["/venv/bin/python", "-m"])

    def test_test_fit_present_only_when_requested(self):
        """M1 kill: if --test-fit is dropped, the flag is absent."""
        with_fit = export_runner.build_argv(
            "/venv/bin/python", "/repos/proj", "cfg-a", test_fit=True
        )
        without_fit = export_runner.build_argv(
            "/venv/bin/python", "/repos/proj", "cfg-a", test_fit=False
        )
        self.assertIn("--test-fit", with_fit)
        self.assertNotIn("--test-fit", without_fit)

    def test_out_flag_present_only_when_out_dir_given(self):
        """M3 kill: if --out is dropped when out_dir is given, it would be absent."""
        with_out = export_runner.build_argv(
            "/venv/bin/python", "/repos/proj", "cfg-a", out_dir="/tmp/out"
        )
        without_out = export_runner.build_argv(
            "/venv/bin/python", "/repos/proj", "cfg-a", out_dir=None
        )
        self.assertIn("--out", with_out)
        self.assertNotIn("--out", without_out)
        # Also verify the value follows the flag.
        out_idx = with_out.index("--out")
        self.assertEqual(with_out[out_idx + 1], "/tmp/out")


class RunExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        # The copied fixture acts as the venv interpreter.
        self.fake_python = Path(self.tmp) / "fake_venv_python"
        shutil.copy(FIXTURE, self.fake_python)
        os.chmod(self.fake_python, 0o755)
        self.env_patch = mock.patch.dict(os.environ, {"FAKE_EXIT_CODE": "0"})
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_collecting(self, **kwargs):
        lines = []
        code = export_runner.run_export(
            self.fake_python,
            "/repos/proj",
            "cfg-a",
            on_line=lambda stream, line: lines.append((stream, line)),
            **kwargs,
        )
        return code, lines

    def test_child_runs_under_given_interpreter_with_export_args(self):
        code, lines = self.run_collecting(test_fit=True, out_dir="/tmp/out")
        self.assertEqual(code, 0)
        stdout_lines = [line for stream, line in lines if stream == "stdout"]
        header = json.loads(stdout_lines[0])["argv"]
        self.assertEqual(header[0], str(self.fake_python))
        self.assertEqual(
            header[1:],
            ["-m", "cadforge.export", "/repos/proj", "cfg-a", "--test-fit", "--out", "/tmp/out"],
        )

    def test_stdout_and_stderr_emitted_line_by_line_in_order(self):
        """M8/M9 kill: rstrip is required (M8) and labels are correct (M9)."""
        _, lines = self.run_collecting()
        stdout = [line for stream, line in lines if stream == "stdout"]
        stderr = [line for stream, line in lines if stream == "stderr"]
        self.assertEqual(stdout[1:], ["progress 1", "progress 2"])
        self.assertEqual(stderr, ["warning 1"])
        # No trailing newline on any received line (M8).
        for _, line in lines:
            self.assertNotIn("\n", line)

    def test_exit_code_is_returned(self):
        """M7 kill: if run_export always returns 0, the actual exit code is lost."""
        with mock.patch.dict(os.environ, {"FAKE_EXIT_CODE": "3"}):
            code, _ = self.run_collecting()
        self.assertEqual(code, 3)

    def test_run_export_without_options_omits_test_fit_and_out(self):
        _, lines = self.run_collecting()
        stdout_lines = [line for stream, line in lines if stream == "stdout"]
        header = json.loads(stdout_lines[0])["argv"]
        self.assertEqual(header[1:], ["-m", "cadforge.export", "/repos/proj", "cfg-a"])

    def test_exit_code_returned_without_callback(self):
        with mock.patch.dict(os.environ, {"FAKE_EXIT_CODE": "5"}):
            code = export_runner.run_export(self.fake_python, "/repos/proj", "cfg-a")
        self.assertEqual(code, 5)

    def test_runs_without_callback(self):
        code = export_runner.run_export(self.fake_python, "/repos/proj", "cfg-a")
        self.assertEqual(code, 0)

    def test_missing_interpreter_raises_before_starting_child(self):
        missing = Path(self.tmp) / "no_such_python"
        lines = []
        with self.assertRaises(FileNotFoundError):
            export_runner.run_export(
                missing, "/repos/proj", "cfg-a", on_line=lambda s, l: lines.append(l)
            )
        self.assertEqual(lines, [])

    def test_directory_interpreter_raises_file_not_found(self):
        """M4 kill (directory variant): a directory is not a file, must raise before start."""
        lines = []
        with self.assertRaises(FileNotFoundError):
            export_runner.run_export(
                self.tmp,  # a directory, not a file
                "/repos/proj",
                "cfg-a",
                on_line=lambda s, l: lines.append(l),
            )
        self.assertEqual(lines, [])


class CallbackErrorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        # The stall stub acts as the venv interpreter: it writes one stderr line and keeps running.
        self.fake_python = Path(self.tmp) / "fake_venv_python"
        shutil.copy(STALL_FIXTURE, self.fake_python)
        os.chmod(self.fake_python, 0o755)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_callback_error_kills_live_child_and_raises_promptly(self):
        """M5/M6 kill: proc.kill() must run and the error must propagate."""
        def boom(stream, line):
            if stream == "stderr":
                raise RuntimeError("callback failed")

        start = time.monotonic()
        with self.assertRaises(RuntimeError):
            export_runner.run_export(
                self.fake_python, "/repos/proj", "cfg-a", on_line=boom
            )
        self.assertLess(time.monotonic() - start, 10)

    def test_proc_kill_invoked_on_callback_error(self):
        """M5 kill: verifies proc.kill() is invoked when on_line raises.

        We use the real stall fixture (which writes one stderr line then sleeps 30s).
        We capture the Popen instance and mock its kill method. If the proc.kill()
        call in run_export's error path is removed (or if _pump's on_error is dropped),
        the kill would not be invoked and the test would fail."""
        def boom(stream, line):
            if stream == "stderr":
                raise RuntimeError("callback failed")

        fake_python = Path(self.tmp) / "fake_venv_python_kill"
        shutil.copy(STALL_FIXTURE, fake_python)
        os.chmod(fake_python, 0o755)

        # Save the real Popen before patching to avoid recursion.
        _real_popen = subprocess.Popen
        captured_instance = []

        def capturing_popen(*args, **kwargs):
            inst = _real_popen(*args, **kwargs)
            captured_instance.append(inst)
            inst.kill = mock.MagicMock(side_effect=inst.kill)
            return inst

        with mock.patch("subprocess.Popen", side_effect=capturing_popen):
            with self.assertRaises(RuntimeError):
                export_runner.run_export(
                    fake_python, "/repos/proj", "cfg-a", on_line=boom
                )
            self.assertEqual(len(captured_instance), 1, "exactly one child process should be started")
            self.assertTrue(captured_instance[0].kill.called, "proc.kill must be invoked on callback error")

    def test_stdout_callback_error_kills_live_child_and_raises_promptly(self):
        stdout_stall = Path(__file__).resolve().parent / "fixtures" / "fake_cadforge_stall_stdout.py"
        fake_python = Path(self.tmp) / "fake_venv_python_stdout"
        shutil.copy(stdout_stall, fake_python)
        os.chmod(fake_python, 0o755)

        def boom(stream, line):
            if stream == "stdout":
                raise RuntimeError("callback failed")

        start = time.monotonic()
        with self.assertRaises(RuntimeError):
            export_runner.run_export(fake_python, "/repos/proj", "cfg-a", on_line=boom)
        self.assertLess(time.monotonic() - start, 10)


    def test_callback_error_reaps_child_on_both_stream_paths(self):
        fixtures = {
            "stderr": STALL_FIXTURE,
            "stdout": Path(__file__).resolve().parent / "fixtures" / "fake_cadforge_stall_stdout.py",
        }
        for stream_to_fail, fixture in fixtures.items():
            with self.subTest(stream=stream_to_fail):
                fake_python = Path(self.tmp) / f"fake_venv_python_{stream_to_fail}"
                shutil.copy(fixture, fake_python)
                os.chmod(fake_python, 0o755)
                started = []
                real_popen = subprocess.Popen

                class RecordingPopen(real_popen):
                    def __init__(self, *args, **kwargs):
                        super().__init__(*args, **kwargs)
                        self.wait_calls = 0
                        started.append(self)

                    def wait(self, *args, **kwargs):
                        self.wait_calls += 1
                        return super().wait(*args, **kwargs)

                def boom(stream, line):
                    if stream == stream_to_fail:
                        raise RuntimeError("callback failed")

                with mock.patch.object(subprocess, "Popen", RecordingPopen):
                    with self.assertRaises(RuntimeError):
                        export_runner.run_export(fake_python, "/repos/proj", "cfg-a", on_line=boom)

                self.assertEqual(len(started), 1)
                child = started[0]
                self.assertGreater(child.wait_calls, 0)
                self.assertIsNotNone(child.returncode)


if __name__ == "__main__":
    unittest.main()

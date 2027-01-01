"""Host tests for the serial reboot regression runner (requires pyserial)."""

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import warm_reboot as reboot


class Console:
    def __init__(self, chunks=(), boot=b"Linux version 6.18\r\nlogin:"):
        self.chunks = list(chunks)
        self.boot = boot
        self.events = []

    def read(self, size):
        data = self.chunks.pop(0) if self.chunks else b""
        self.events.append(("read", data))
        return data

    def write(self, data):
        self.events.append(("write", data))
        if data == b"\r\n":
            self.chunks.append(b"# ")
        elif data == b"root\r\n":
            self.chunks.append(b"# ")
        elif data == b"sync; reboot\r\n":
            self.chunks.append(self.boot)
        elif data.startswith(b"printf"):
            self.chunks.append(reboot.READY)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class RebootTests(unittest.TestCase):
    def test_split_marker(self):
        port = Console([b"boot\r\nlo", b"gin:"])
        log = io.BytesIO()
        self.assertEqual(reboot.receive(port, b"login:", 1, log), b"boot\r\nlogin:")
        self.assertEqual(log.getvalue(), b"boot\r\nlogin:")

    def test_panic_before_login_fails(self):
        port = Console([b"Kernel pan", b"ic\r\nlogin:"])
        with self.assertRaisesRegex(RuntimeError, "boot failure"):
            reboot.receive(port, b"login:", 1, io.BytesIO())

    def test_timeout_fails(self):
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            reboot.receive(Console(), b"login:", 0, io.BytesIO())

    def test_login_waits_for_shell_before_command(self):
        port = Console()
        reboot.ready(port, 1, io.BytesIO())
        self.assertEqual(port.events[:3], [
            ("write", b"root\r\n"), ("read", b"# "),
            ("write", b"printf '\\036WARMBOOT_READY\\037\\n'\r\n"),
        ])

    def run_console(self, port, log_dir):
        argv = ["warm_reboot.py", "--port", "test", "--cycles", "3",
                "--timeout", "1", "--log-dir", str(log_dir)]
        with patch.object(sys, "argv", argv), \
                patch.object(reboot.serial, "Serial", return_value=port), \
                contextlib.redirect_stdout(io.StringIO()):
            reboot.main()

    def test_repeated_boots_keep_logs_without_reset_lines(self):
        port = Console()
        with tempfile.TemporaryDirectory() as tmp:
            self.run_console(port, tmp)
            self.assertEqual(len(list(Path(tmp).glob("reboot-*.log"))), 3)
            self.assertIn(reboot.READY, (Path(tmp) / "reboot-03.log").read_bytes())
        self.assertFalse(port.dtr)
        self.assertFalse(port.rts)

    def test_login_without_boot_banner_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "without a new Linux boot"):
                self.run_console(Console(boot=b"login:"), tmp)


if __name__ == "__main__":
    unittest.main()

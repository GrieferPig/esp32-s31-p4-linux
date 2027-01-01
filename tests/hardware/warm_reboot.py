#!/usr/bin/env python3
"""Check passwordless-root Linux warm reboots over a serial console.

Requires pyserial. Opens the port without toggling DTR/RTS, so a failed
software reset cannot be hidden by a USB-UART hardware reset.
"""

import argparse
from pathlib import Path
import sys
import time

import serial

READY = b"\x1eWARMBOOT_READY\x1f"
FAILURES = (b"Kernel panic", b"Oops [", b"LP boot failed:")


def receive(port, marker, timeout, log):
    markers = (marker,) if isinstance(marker, bytes) else marker
    deadline = time.monotonic() + timeout
    data = bytearray()
    while time.monotonic() < deadline:
        chunk = port.read(8192)
        if chunk:
            log.write(chunk)
            log.flush()
            data.extend(chunk)
            if any(failure in data for failure in FAILURES):
                raise RuntimeError("boot failure; see serial log")
            if any(item in data for item in markers):
                return bytes(data)
    raise RuntimeError(f"timed out waiting for {marker!r}; see serial log")


def ready(port, timeout, log, login=True):
    if login:
        port.write(b"root\r\n")
        receive(port, b"# ", timeout, log)
    port.write(b"printf '\\036WARMBOOT_READY\\037\\n'\r\n")
    receive(port, READY, timeout, log)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--cycles", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--log-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.cycles < 1 or args.timeout <= 0:
        parser.error("cycles and timeout must be positive")
    args.log_dir.mkdir(parents=True, exist_ok=True)

    port = serial.Serial(port=None, baudrate=args.baud, timeout=0.1)
    port.dtr = False
    port.rts = False
    port.port = args.port
    with port:
        with (args.log_dir / "initial.log").open("wb") as log:
            # Start at an idle login prompt. A running shell is also accepted.
            port.write(b"\r\n")
            initial = receive(port, (b"login:", b"# "), args.timeout, log)
            ready(port, args.timeout, log, login=b"login:" in initial)

        for cycle in range(1, args.cycles + 1):
            with (args.log_dir / f"reboot-{cycle:02d}.log").open("wb") as log:
                port.write(b"sync; reboot\r\n")
                boot = receive(port, b"login:", args.timeout, log)
                if b"Linux version " not in boot:
                    raise RuntimeError("login appeared without a new Linux boot")
                ready(port, args.timeout, log)
            print(f"warm reboot {cycle}/{args.cycles}: PASS", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, serial.SerialException) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)

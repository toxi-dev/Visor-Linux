#!/usr/bin/python3 -IB
"""Terminate only the QEMU child when the guest confirms a blocked extraction."""
import os
from pathlib import Path
import select
import subprocess
import sys
import time

args = sys.argv[1:]
if (not args or args[0] != "qemu-system-x86_64" or not Path("cut.qcow2").is_file()
        or "if=virtio,format=qcow2,file=cut.qcow2" not in args):
    sys.exit("Expected the disposable cut overlay")
child = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
try:
    deadline = time.monotonic() + 115
    tail = b""
    while time.monotonic() < deadline:
        if not select.select([child.stdout], [], [], 1)[0]:
            continue
        data = os.read(child.stdout.fileno(), 16384)
        if not data:
            break
        os.write(1, data)
        tail = (tail + data)[-4096:]
        if b"VM_CUT_POINT visor-readiness.desktop" in tail:
            child.kill()
            if child.wait(timeout=15) == -9:
                print("HOST_POWER_CUT_CONFIRMED")
                sys.exit(0)
            break
    sys.exit("VM stopped without a verified extraction cut")
finally:
    if child.poll() is None:
        child.kill()
        child.wait()

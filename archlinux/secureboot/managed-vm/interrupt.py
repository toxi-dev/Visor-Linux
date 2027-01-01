#!/usr/bin/python3 -IB
"""VM-only fault injection after pacman exits, before signing finishes."""
import json
import os
from pathlib import Path
import pty
import select
import signal
import sys
import time

if not Path("/lab/upgraded").is_file() or not Path("/lab/vm-token").is_file():
    sys.exit("Disposable VM only")
journal = Path("/var/lib/visor/secure-boot/update-transaction.json")
if json.loads(journal.read_text())["stage"] != "verified":
    sys.exit("Expected verified starting journal")
pid, master = pty.fork()
if pid == 0:
    os.execv("/usr/local/bin/visor-secure-update", ["visor-secure-update", "--", "visor-vm-recovery"])
buffer = b""
accepted = running = False
end = time.monotonic() + 120
while time.monotonic() < end:
    stage = json.loads(journal.read_text())["stage"]
    if stage == "packages-running":
        running = True
    if running and stage == "packages-complete":
        os.killpg(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
        print("VM_INTERRUPTED packages-running -> packages-complete")
        break
    if not select.select([master], [], [], 0.005)[0]:
        continue
    try:
        data = os.read(master, 4096)
    except OSError:
        sys.exit("Update terminated before fault injection")
    os.write(1, data)
    buffer = (buffer + data)[-8192:]
    if b"Proceed with installation? [Y/n]" in buffer and not accepted:
        os.write(master, b"y\n")
        accepted = True
else:
    sys.exit("Did not observe package completion")

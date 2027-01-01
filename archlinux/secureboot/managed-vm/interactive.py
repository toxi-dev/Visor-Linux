import os
import pty
import select
import sys
import time

mode = sys.argv[1]
args = ["--install", "visor-vm-boot"] if mode == "update" else ["--repair"]
pid, master = pty.fork()
if pid == 0:
    os.execv("/usr/bin/runuser", ["runuser", "-u", "vmtester", "--", "/usr/local/bin/visor-update", *args])
seen = set()
buffer = b""
prompts = [b"Continue to pacman? [y/N]", b"Proceed with installation? [Y/n]"] if mode == "update" else [b"Continue recovery? [y/N]"]
end = time.monotonic() + 125
while time.monotonic() < end:
    if not select.select([master], [], [], 1)[0]:
        continue
    try:
        data = os.read(master, 4096)
    except OSError:
        break
    if not data:
        break
    os.write(1, data)
    buffer = (buffer + data)[-8192:]
    for prompt in prompts:
        if prompt in buffer and prompt not in seen:
            seen.add(prompt)
            os.write(master, b"y\n")
else:
    raise TimeoutError("Unexpected interactive prompt")
if os.waitpid(pid, 0)[1] or len(seen) != len(prompts):
    sys.exit("VM interaction failed")

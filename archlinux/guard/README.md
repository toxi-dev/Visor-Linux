# ThreatIntercept Guard

All editions include an optional launcher for [ThreatIntercept Guard](https://github.com/toxi-dev/ThreatIntercept-Guard).
The launcher adds no startup service or scheduled scans. The initial download
requires your approval.

1. Find **ThreatIntercept Guard** in the application menu or run `visor-guard`
   from your desktop account.
2. Select **Download and open** to get the 28.1 MiB Linux x64 package from
   GitHub. Allow 128 MiB of free space for setup. Cancel to leave it uninstalled.
3. In Guard, choose whether to enable monitoring and install the managed
   ClamAV engine and definitions. These require additional resources.
   Signature coverage is limited until the engine and definitions are ready.

Guard inspects files the account can read. A clean result cannot guarantee
that a file is safe. The launcher never asks for an administrator password.

## Live sessions and removal

Changes in a live session disappear at reboot. Offline boot blocks the initial
download. On disk, the launcher reuses its installed copy without another
download. The application stores its own settings separately.

Close Guard and stop any monitoring you enabled before removing it.
Right-click its shortcut and select **Remove downloaded app** or run
`visor-guard --remove`. Confirm removal of the application directory
`~/.local/share/visor-guard/0.3.16/`. Separate settings, engine data,
saved reports and quarantine remain. Reopen the shortcut to reinstall.

## Verification and maintenance

The [launcher](visor-guard) pins the [0.3.16 standalone archive](https://github.com/toxi-dev/ThreatIntercept-Guard/releases/tag/v0.3.16).
Before extraction it checks the package size and SHA-256, accepts only
ordinary files and directories inside the expected bundle, and checks
the GUI executable again before each launch.

The package pin was verified against the publisher's
[signed Linux manifest](https://github.com/toxi-dev/ThreatIntercept-Guard/blob/main/updates/linux-x64-v1.json)
using the [Guard release public key](https://github.com/toxi-dev/ThreatIntercept-Guard/blob/main/desktop/guard/release_config.py).
The manifest follows upstream releases and may change. To refresh the pin,
verify the signed manifest, product, platform, version, URL, size and digest.
Test the Linux GUI, CLI and removal before changing the version and hashes.
Visor Updates covers Arch packages. This optional application has its own
release channel.

Run the offline checks from the repository root with
`python3 -B -m unittest discover -s archlinux/guard`.

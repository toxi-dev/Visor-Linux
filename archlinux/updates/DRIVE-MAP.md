# Visor Drive Map

An offline, read-only storage view in the applications menu or terminal.
On an enrolled Visor release, the optional signed package can be added in a
normal full system transaction:

```sh
visor-update --install visor-drive-map
visor-drive-map
visor-drive-map --json
```

The feature distinguishes device hierarchy, removable media, capacity,
reported filesystem/encryption metadata, actual mounted paths, current root
and confirmed mounted EFI partitions. The mount identities are corroborated
against the current kernel mount table. A conflicting or stacked mount
remains unconfirmed. LUKS and BitLocker are reported only when local udev
metadata identifies them; absent metadata is not evidence that a volume is
empty, unlocked or unused. No UUID or hardware serial is requested. Labels
and mount paths can reveal local names, so keep reports private. Device
contents are never read by the tool. There is no mount/unlock, automount,
format or partition operation, network request, telemetry or sudo prompt.
It is not a replacement for KDE Partition Manager.

Build on Arch using the non-root native package builder:

```sh
archlinux/updates/build-drive-map-package.sh 2027.01.01.3 /absolute/output
```

Include the unsigned development package alongside reviewed system-tools
and desktop packages in the signed repository staging command only after
qualification and release signing. This optional package does **not** change
any legacy Home enrollment path, desktop package dependencies or EFI state.
The CLI and desktop launcher are package-owned. No release or ISO is
published by this builder.

## Qualification

The fixture unit tests use no block-device access, including mismatched or
stacked mountpoints, current root, confirmed EFI, LUKS/BitLocker metadata,
USB, unknown states and hostile text. Run `test-drive-map-package.sh` only
inside a disposable network-disabled Arch container with native package
dependencies and an unprivileged builder. It stages the native tools,
edition packages and Drive Map with a disposable signing key, installs
the Home edition, then invokes the actual interactive
`visor-update --install visor-drive-map` path. It validates package ownership,
launcher metadata and unprivileged installed CLI output. No production trust,
firmware or physical storage is modified.

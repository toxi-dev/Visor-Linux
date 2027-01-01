# Native Visor system-tools update package

The base OS stays on Arch's normal full upgrade mechanism. This package makes
Visor-owned maintenance commands, Secure Boot helpers, installed-system hooks,
and the Guard/Cyphra launchers native pacman-owned files so future revisions can
be delivered through a separately signed Visor repository rather than another
ISO. It does not package personal configuration, browser profiles, signing
credentials, firmware files, kernel images, edition-specific desktop assets,
or the installer.

Build on Arch Linux as an unprivileged user with pacman, fakeroot and standard
build tools. From a reviewed commit:

```sh
archlinux/updates/build-system-package.sh 2027.01.01.1 /absolute/output
```

The package is unsigned at this stage. Only a separate, owner-approved release
key should sign packages, never a Secure Boot owner key. Release signing and
repository publication are not automated here. Do not install an unsigned
artifact or configure a repo until the signing fingerprint has been verified
out of band and its public key explicitly imported and trusted.
Require both package and repository database signatures. The intended sync
repository uses `SigLevel = Required TrustedOnly`; any local bootstrap must
also require trusted local package signatures.

Existing Visor previews have files in the manifest that are not owned by pacman.
Do not use global `--overwrite '*'`. First migration needs an audited per-file
inventory, verified historical source hashes, a recovery copy and exact
path-only conflict handling. The package is for installed Visor systems, not
the live ISO. No migration or public release is performed by this builder.

## Qualification

The first two development packages were built with native makepkg in an
unprivileged Arch container, then installed and upgraded using a separate
disposable Arch container with networking disabled. A one-day ephemeral
OpenPGP release key signed both packages and the repository database.
Unsigned local packages, an untrusted key, an unowned legacy file conflict
and a tampered signed package were rejected. Once the ephemeral key was
explicitly trusted, a single backed-up exact-path migration succeeded,
followed by a normal signed repository upgrade. Pacman reported 24 paths,
zero altered files, and the installed updater matched the package payload.
The test-only container skips dependency resolution because it does not
contain the Visor desktop; real deployment must resolve all dependencies
normally and keep signature requirements enabled. No permanent signing
key, public repository or physical installation was altered.

Run the qualification using `test-system-package.sh` inside a disposable
Arch container with no network and the two unsigned development packages
mounted read-only under /packages. The script refuses other environments.

## Checking an enrolled installation

Run `visor-update --release` offline. The package version must agree with
`/usr/share/visor/system-tools-version`. For example, 2027.01.01.3-1 means
Visor system tools release 2027.01.01.3, pacman build 1. This identifies the
packaged maintenance tools only. It says nothing about the original ISO,
Plasma theme, edition assets, browser payload, installer or firmware.

A release administrator must already have provisioned a trusted signing
key and an explicit [visor] section with `SigLevel = Required TrustedOnly`,
a Server and normal Usage. No production server or trust anchor is bundled.
The pacman keyring defines trust. This does not pin a particular signer.
Arch databases retain their usual independent policy.

`visor-update --check` uses checkupdates' temporary database and rejects
ambiguous package sources, older Visor mirrors and missing release upgrades.
The interactive command still runs one full pacman upgrade, including any
requested packages. The managed path rechecks repository policy before
pacman and retains its transaction journal and post-upgrade signing steps.
Pacman refreshes again at installation, so inspect its final plan.

## Legacy preview inventory

The release-engineering script `audit-preview.py` defaults to the 14
unowned files from the frozen 8c80527 source manifest. Use
`audit-preview.py --baseline ee6a1ed-guard0317-rescue --plan` for the
older 12-file layout. Its exact baseline is ee6a1ed with the cd329c3
Guard 0.3.17 launcher and one secure updater edit from `ro,nologreplay,`
to `ro,rescue=nologreplay,` plus one extra final newline. Both Readiness
paths must be absent and unowned on that layout. No mixed revisions
are accepted. The JSON plan lists every conflicting path and new file,
including the release marker. It never installs anything. Replace
`--plan` with `--backup` only when a separate backup is wanted.
Reproduce the older inventory in a disposable container with
`test-preview-plan.sh` from a checkout containing those commits.

Before enrollment the release process must independently verify the
signed target manifest and recheck ownership and hashes under a lock.
The legacy updater predates the durable journal. A privileged migration
must preserve the managed gate across replacement of the running updater,
record package completion and verify the re-signed boot image. Until
that transition is qualified, the plan deliberately has no execute mode.

The audit checks package
ownership, directory safety, file type, links, modes and SHA-256 before
making any copy. On that exact installed preview an administrator can run
the reviewed script without arguments to audit, or use `--backup` to create
an independent private directory under /var/lib with verified file copies.
The copies preserve file contents and modes. They are not a system snapshot.
No automatic enrollment, rollback or conflict override is implemented.
Other previews require a separately reviewed inventory. Stop on any mismatch.

## Offline dual-repository qualification

Build test revisions 2027.01.01.2 and 2027.01.01.3 from the source under
test. Mount their output read-only at /packages in a fresh network-disabled
Arch Docker container with a builder account, base-devel, pacman-contrib,
Python, sudo and the package dependencies installed. Run
`test-release-upgrade.sh` only there. It replaces the container pacman
configuration, creates ephemeral test trust, and allows the builder to run
the exact full-upgrade command there. It tests weak database policies on
both paths, then drives the installed desktop updater through a pseudo-TTY.
The second signed repository holds an independent fixture package.
Both revisions can use identical code to exercise release metadata and
delivery. This test does not exercise firmware, real signing keys or booting.

## Installed desktop packages

The same builder takes an optional third argument for the installed
edition. For example, these build two separate unsigned packages.

```sh
archlinux/updates/build-system-package.sh 2027.01.01.3 /absolute/output
archlinux/updates/build-system-package.sh 2027.01.01.3 /absolute/output home
```

Select exactly one desktop package for the installed variant. The accepted
values are home, cybersecurity and cybersecurity-lab. The matching
visor-desktop-EDITION package depends on visor-system-tools. Its 19 files
come from the ISO desktop renderer and the explicit desktop manifest,
with a separate desktop-version file. They cover Settings, Inspect,
Guide, launchers, icons, artwork, the color scheme and the fastfetch logo.
The Lab edition keeps its Lab menu action. The Lab tool itself is separate.
USB editions, installer, display manager configuration, panel defaults,
home directories, browser payloads and user preferences are excluded.

This is a build and upgrade path for package-owned installations. Existing
unowned desktop files need their own audited migration. The tools-only
preview audit does not authorize replacement of any desktop files.
Do not install a different edition over the current desktop.

For the offline qualification above, put both test versions of the chosen
desktop package alongside the tools builds. Pass the edition as the first
argument to test-release-upgrade.sh. Use a fresh container per edition
with qt6-declarative, konsole and kdialog installed. The test checks the
installed Guide edition and desktop version and runs pacman -Qkk.

## Home preview enrollment qualification

`audit-preview.py --baseline ee6a1ed-guard0317-rescue-home --plan` adds the
19 immutable Home desktop assets rendered from 87826fb to the 12 legacy
maintenance paths. Every file must be unowned, single-linked, root-controlled,
correctly permissioned and byte-identical to its reviewed version. The two
Readiness files and both version markers must be absent. The plan contains
no executable transaction. The independent backup mode saves all 31 originals.

For an offline integration test, build both tools revisions and both Home
desktop revisions described above, then run
`archlinux/updates/test-preview-plan.sh /absolute/path/to/test-packages`.
The script reconstructs the preview from Git and uses a disposable
network-disabled Arch container. It generates test trust inside that
container only. The qualification script is intentionally excluded from
every package and ISO. It accepts no production installation mode.

The test checks the primary signer and signed checksums, inspects the archive
members, requires trusted local package signatures and constrains pacman -U
to a config with no sync repositories. Only the two explicit packages may
appear in the plan. Pacman must resolve dependencies from installed packages
and the pair itself. Only the 31 exact conflict paths are passed to pacman.
The inventory, transaction state, installed file hashes, package versions
and synthetic image record are checked across the local transaction. A
pretransaction canary aborts on the installed boot hook's targets.

The older updater has no operation lock. The test holds the new operation
flock and reserves the older O_EXCL active pathname without locking that
file, so the managed boot gate cannot interpret enrollment as authorization.
That does not exclude an already running legacy process in its preflight,
arbitrary concurrent root activity or power loss. The synthetic image is
removed from managed state before exercising a separate normal signed
interactive full upgrade. No physical firmware or signing key is involved.

The [managed VM test](../secureboot/managed-vm/) exercises this same
transaction with a real UKI on a virtual ESP under OVMF Secure Boot.
It tests an initramfs-changing update and offline signing recovery with
the same kernel version. A kernel-version transition still needs testing.

Production enrollment requires an authenticated bootstrap and pinned
release identity, verified key custody and repository configuration,
exclusive offline maintenance and a recoverable interrupted migration
protocol. Do not copy the fixture onto a running installation.

## Durable adoption and trust boundaries

The standalone enrollment engine is disabled for production. Its audited
caller is the disposable [managed VM qualification](../secureboot/managed-vm/).
A separate detached signature authenticates bootstrap.json before the test
loader imports the transaction engine and helpers. The primary fingerprint,
public keyring and loader are provisioned by the test image. The single
test build identity and exact Home inventory are intentional constraints.

The engine holds the new operation lock and reserves the old active path
without granting the kernel gate. It checks for conflicting processes,
a pacman lock, pending image and update journal. It checks free blocks,
inodes, trust paths, exact signatures, package metadata, the signed image
and unrelated installed package versions. Its backup tree, local-only
pacman configuration and first journal are synced before directory rename.
Later journal replacements use file sync, atomic rename and directory sync.

| Durable state | Required evidence | Outcome |
| --- | --- | --- |
| prepared | Exact original files, package inventory and backup | Revalidate before adoption |
| adopting, no packages | Exact original state, every old path and every planned absence | Retry the bounded local transaction |
| adopting, both packages | Exact versions, owners, file hashes, modes, backup and boot identity | Verify without reinstalling |
| verified | Same verified enrollment snapshot | No transaction |
| Partial, unknown, modified or conflicting | Any mismatch | Stop and retain evidence |

Do not replay the enrollment engine after subsequent system upgrades.
A stale active marker is a refusal, never a reason to unlink someone else's
lock. No automatic rollback or partial package repair is attempted.

The separate 03-visor-release.hook checks the current local visor.db
and its detached signature before installing or upgrading visor-* packages.
The dedicated root-only release.gpg and release.pin are independent of the
general pacman keyring. The test in test-pin.sh deliberately trusts both
the intended and a different signer in both keyrings. The hook requires
the intended primary fingerprint, including when a subkey signs. Arch's
own package and database policies remain in force. The hook does not
authenticate arbitrary local pacman -U inputs or guarantee mirror freshness.
The local adoption path authenticates its exact archives separately.

For production, distribute the reviewed loader and fingerprint through a
separately authenticated maintenance image, verify the public fingerprint
out of band and keep the private release key offline. Require a dedicated
maintenance boot that excludes legacy preflight and concurrent package
changes. Provision the hook and trust files in that protected environment
before enabling normal updates. Keep a tested recovery image, define
signed key rotation and rollback policy and qualify actual power loss,
including interruption during package extraction. No production key or
public repository is configured by these fixtures.

See [Home maintenance kits](MAINTENANCE.md) for detached signatures,
independent trust, offline verification and mixed-transaction rescue.
The inspection workflow cannot enable physical enrollment.

### Reproducible build location

Native makepkg records its builddir and startdir in .BUILDINFO. Two otherwise
identical builds in random temporary directories have identical installed
payloads but differing .BUILDINFO and .MTREE bytes. For byte-for-byte
comparison in independent disposable Arch containers use the same explicit
unused absolute directory, for example
`VISOR_REPRO_BUILD_DIR=/tmp/visor-release-repro`. The builder creates it
atomically, refuses an existing path and removes only its own workspace.
Use identical reviewed source, package version, build environment and
SOURCE_DATE_EPOCH. The optional Drive Map builder supports the same setting.

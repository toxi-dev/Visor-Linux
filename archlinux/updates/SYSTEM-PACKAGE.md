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

The release-engineering script `audit-preview.py` covers only the 14
unowned files from the frozen 8c80527 source manifest. It checks package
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

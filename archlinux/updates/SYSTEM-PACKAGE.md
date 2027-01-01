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

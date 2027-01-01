# Stage a Visor release repository

Use a reviewed native package build on Arch. The separate release signing
primary key (or its signing subkey) must be selected by its full fingerprint.
Do not use the EFI Secure Boot owner key. Keep private signing material in
owner-controlled encrypted custody, never on a public mirror, in source
control or in a release artifact. The tool does not generate production keys,
change trust, install packages, upload files or modify a running repository.

From an unprivileged release-signing account with GnuPG, pacman repo-add,
libarchive/bsdtar, Python and standard shell tools:

```sh
archlinux/updates/stage-signed-repository.sh "$REVIEWED_PRIMARY_FINGERPRINT" "$REVIEWED_SOURCE_COMMIT" \
  /absolute/private/staging/visor-release-2027.01.01.3 \
  /absolute/build/visor-system-tools-2027.01.01.3-1-any.pkg.tar.zst
```

All package paths and the existing output parent are absolute; the output
directory must not already exist. Review the build and source commit before
signing. A new snapshot is constructed in a private sister directory and
renamed only after validation. The tool does not attest that arbitrary input
packages were built from the claimed commit; that review remains the release
signer's responsibility.

It checks package identity and duplicate filenames/names, signs each package
and both repository indexes under the selected key, verifies all signatures
and the embedded package signatures and checksums, and produces regular
`visor.db`, `visor.db.sig`, `visor.files`, `visor.files.sig` files for static
hosting. A signed JSON manifest records the source commit, signing fingerprint
and exact artifact hashes. Only the public key is exported into the snapshot.
Repository clients must verify the public key's fingerprint independently;
the public key next to a package is not proof of trust by itself.

Publish a **complete** reviewed snapshot atomically on a versioned HTTPS
static repository, retaining previous artifacts and signed DB generations.
Do not replace an active DB or its detached signature one at a time; it can
cause unavoidable transient download failures. Keep old package filenames
immutable, never replace same-version bytes, maintain rollback/recovery
records, and configure clients to require trusted package and DB signatures
for [visor]. The desktop updater lab tests address accidental old mirrors;
static signatures alone cannot detect an indefinitely withheld newer release.
The production host, signing key custody and first-install trust enrollment are
separate operator decisions.

## Qualification

Run `test-stage-repository.sh` inside a disposable network-disabled Arch Docker
container with a non-root builder account, the native system-tools package and
its runtime dependencies, and the staging script mounted read-only. This
uses an ephemeral signing key only, tests duplicate / wrong key / existing
output rejection, validates all manifest artifacts, installs the package via
normal dependency-resolved pacman with required trusted package and DB
signatures, checks package ownership and file integrity, and rejects a
tampered DB. No production trust or publication takes place.

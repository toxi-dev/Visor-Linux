# Verifying a Home maintenance kit

This is a release-engineering and offline inspection workflow. Physical
adoption remains disabled. There is no execution command. No network,
GitHub credentials, private signing key or key import is needed for verification.

## Trust and staging

Use a reviewed, read-only copy of the release tools with Python 3.13+, zstd
and GnuPG. The owner keeps the passphrase-protected private release key on
a separate signing station. Obtain a minimal binary public keyring and the
complete 40-character primary fingerprint through an independent authenticated
channel. Confirm the fingerprint with the owner, separately from the package
host. Do not trust a key downloaded alongside an update.

Stage only from the reviewed checkout and an already signed local snapshot
made with stage-signed-repository.sh. Confirm the exact release commit,
package revision and HTTPS endpoint with the release owner. For a GitHub
project Pages site the path ends in /repo/x86_64. No host is assumed or
contacted. The URL is signed as metadata and must match exactly. Never
embed tokens in it.

The following commands assume the operator has independently supplied
the variables shown. The signing step runs unprivileged using the existing
GnuPG signing agent. It creates a new local directory and refuses reuse.

```bash
/trusted/updates/stage-signed-repository.sh "$PRIMARY" "$REVIEWED_COMMIT" \
    "$LOCAL_SIGNED_SNAPSHOT" "$ABSOLUTE_TOOLS_PACKAGE" "$ABSOLUTE_HOME_PACKAGE"
common=(--fingerprint "$PRIMARY" --keyring "$PUBLIC_RING"
        --url "$REPOSITORY_URL" --commit "$REVIEWED_COMMIT"
        --version "$VERSION_WITH_PKGREL" --kit "$ABSOLUTE_NEW_KIT")
/trusted/updates/maintenance-kit.py stage "${common[@]}" --source "$LOCAL_SIGNED_SNAPSHOT"
```

The kit contains the signed loader, signed maintenance and release manifests,
signed repository database, two signed Home packages, audit and enrollment
helpers and the pinned-database hook. It excludes the keyring, production
credentials and the VM and container scripts. The maintenance manifest
commits to all selected artifact hashes and the endpoint. Staging does
not prove the relationship between a supplied source commit and a binary.
Reproducible build comparison and source review precede signing.

## Offline inspection

Boot trusted, independently verified maintenance media with networking
disabled. Keep the target system stopped. Attach the kit and independent
public keyring read-only. Set the same variables, including the actual
absolute kit directory on this machine. Run the verifier from trusted
media, never from the unverified kit. The verifier needs the same reviewed
helper versions beside it. It authenticates both detached signatures,
checks the per-file hashes, verifies the original package and database
signatures and compares archive paths, modes and release markers. It does
not inspect or modify an installed system.

```bash
/trusted/updates/maintenance-kit.py verify "${common[@]}"
```

Stop on any discrepancy. Compare the owner-approved release revision with
the current deployment to prevent replay of an authentic but obsolete kit.
Only a separately approved maintenance image may eventually provision the
root-only pin and keyring, install the database hook or perform adoption.
The reviewed URL alone does not establish repository freshness or availability.

## If adoption was interrupted

1. Do not launch partially replaced commands, rerun pacman, remove a lock,
   sign a new image or boot a changed installation for ordinary use.
   Boot separate trusted recovery media. Keep other systems and any signing
   partition unmounted.
2. Confirm disk, root and EFI partition identities from the prior inventory.
   Image the affected drive to separate storage before attempting recovery.
   Preserve the original. Examine only an offline copy. For ext4 start
   read-only with journal replay disabled. A dirty filesystem may hide
   pending changes, so never infer safety from a partial view.
3. Preserve the enrollment directory under /var/lib/visor, original backup,
   journal, pacman local database and logs, lock files, boot image record,
   and a byte-for-byte copy of the EFI partition. Verify the kit independently.
   Check all 31 original backup hashes against the approved preview inventory.
4. Compare both packages' exact versions, ownership, files and markers,
   the unrelated package inventory and signed image identity. A stale lock,
   missing package record, mixed payload or changed boot file is a hard stop.
   The maintenance kit cannot authorize a retry or rollback. Do not copy
   selected backup files over a partially changed package database.
5. For a mixed transaction use a separately validated complete pre-migration
   image restore on a spare disk or a fresh trusted installation with
   personal-data recovery. Retain the damaged image for diagnosis. Verify
   package consistency and a signed boot from the recovered copy before
   considering any owner-approved change to the original drive.

The VM exercises process interruption, a controlled hard stop during
extraction and safe refusal. It cannot establish universal power-loss safety
or guarantee recovery of arbitrary hardware or filesystem damage.

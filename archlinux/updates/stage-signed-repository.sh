#!/usr/bin/env bash
# Stage a new immutable Visor pacman repository snapshot. Never publish it.
set -euo pipefail
umask 077
export LC_ALL=C
die() { printf '%s\n' "Visor repository staging stopped: $*" >&2; exit 1; }
[[ $# -ge 4 ]] || die 'usage: stage-signed-repository.sh FINGERPRINT SOURCE_COMMIT ABSOLUTE_NEW_DIRECTORY PACKAGE [...]'
(( EUID != 0 )) || die 'run as an unprivileged release signer'
fingerprint=$1; source_commit=$2; output=$3; shift 3
[[ $fingerprint =~ ^[0-9A-F]{40}$ && $source_commit =~ ^[0-9a-f]{40}$ ]] || die 'provide the full reviewed signing fingerprint and source commit'
[[ $output == /* && $output != / && ! -e $output && ! -L $output ]] || die 'output must be a new absolute directory'
parent=$(dirname -- "$output")
[[ $(realpath -e -- "$parent") == "$parent" && -d $parent && -w $parent ]] || die 'choose an existing canonical writable parent'
for command in gpg repo-add bsdtar sha256sum python3; do command -v "$command" >/dev/null || die "missing $command"; done
# Bind the explicitly selected primary key. GPG may use its signing subkey.
key=$(gpg --batch --with-colons --list-secret-keys "$fingerprint" | awk -F: '$1=="sec"{s=1;next} s && $1=="fpr"{print $10;s=0}') || die 'selected signing primary key is missing or ambiguous'
[[ $key == "$fingerprint" ]] || die 'selected signing primary key is missing or ambiguous'
stage=$(mktemp -d -- "$parent/.visor-repository.XXXXXXXX")
trap '[[ ! -d $stage ]] || rm -rf -- "$stage"' EXIT
cd "$stage"
declare -A names=()
packages=()
for package in "$@"; do
    [[ $package == /* && -f $package && ! -L $package ]] || die 'package must be an absolute regular file, not a link'
    name=$(basename -- "$package")
    [[ $name =~ ^visor-[a-z0-9-]+-20[0-9]{2}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*-[1-9][0-9]*-(any|x86_64)\.pkg\.tar\.zst$ ]] || die "unexpected filename $name"
    [[ ! -e $name ]] || die "duplicate filename $name"
    # Copy before validating so package bytes cannot change between checks and signing.
    cp -- "$package" "$name"
    meta=$(bsdtar -xOf "$name" .PKGINFO) || die "could not read metadata for $name"
    pkg=$(printf '%s\n' "$meta" | sed -n 's/^pkgname = //p')
    ver=$(printf '%s\n' "$meta" | sed -n 's/^pkgver = //p')
    arch=$(printf '%s\n' "$meta" | sed -n 's/^arch = //p')
    [[ $pkg =~ ^visor-[a-z0-9-]+$ && $ver =~ ^20[0-9]{2}\.[0-9]{2}\.[0-9]{2}\.[1-9][0-9]*-[1-9][0-9]*$ && $arch =~ ^(any|x86_64)$ ]] || die 'invalid package metadata'
    [[ $name == "$pkg-$ver-$arch.pkg.tar.zst" && ! -v names[$pkg] ]] || die 'package identity mismatch or duplicate package'
    names[$pkg]=$ver
    packages+=("$name")
done
[[ -v names[visor-system-tools] ]] || die 'include the native Visor system-tools package'
verify() {
    local status
    status=$(gpg --batch --status-fd=1 --verify "$1" "$2" 2>/dev/null) || die "signature verification failed for $2"
    if printf '%s\n' "$status" | grep -Eq '^\[GNUPG:\] (REVKEYSIG|EXPKEYSIG|EXPSIG|KEYEXPIRED|SIGEXPIRED|BADSIG|ERRSIG)\b'; then die "expired, revoked or invalid signature for $2"; fi
    [[ $(printf '%s\n' "$status" | awk -v f="$fingerprint" '$2=="VALIDSIG" && ($3==f || $NF==f){n++} END{print n+0}') = 1 ]] || die "signature signer mismatch for $2"
}
for p in "${packages[@]}"; do
    gpg --local-user "$fingerprint" --detach-sign --output "$p.sig" "$p"
    verify "$p.sig" "$p"
done
repo-add --include-sigs --sign --key "$fingerprint" visor.db.tar.gz "${packages[@]}"
# Publish canonical *regular* filenames instead of relying on host-specific symlink support.
for base in visor.db visor.files; do
    [[ -f $base.tar.gz && -f $base.tar.gz.sig ]] || die "repo-add did not sign $base"
    verify "$base.tar.gz.sig" "$base.tar.gz"
    for suffix in '' .sig; do
        if [[ -L $base$suffix ]]; then
            [[ $(readlink -- "$base$suffix") == "$base.tar.gz$suffix" ]] || die 'unexpected repository symlink'
            rm -- "$base$suffix"
        else
            [[ ! -e $base$suffix ]] || die 'unexpected existing repository alias'
        fi
        cp -- "$base.tar.gz$suffix" "$base$suffix"
        [[ $(sha256sum "$base.tar.gz$suffix" | cut -d" " -f1) == $(sha256sum "$base$suffix" | cut -d" " -f1) ]]
    done
    verify "$base.sig" "$base"
done
gpg --batch --armor --export "$fingerprint" > visor-release-key.asc
[[ -s visor-release-key.asc ]] || die 'public key export empty'
# Check the DB contains exactly the requested package identities, not arbitrary package aliases.
python3 - "$fingerprint" "$source_commit" "${packages[@]}" <<'PY'
import base64, hashlib, json, pathlib, sys, tarfile, datetime
fp, source, *files = sys.argv[1:]
def digest(path):
    with pathlib.Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
def parse(raw):
    lines=raw.decode("utf-8").splitlines()
    result={}
    for i,line in enumerate(lines):
        if line.startswith("%") and line.endswith("%"):
            if i+1 >= len(lines) or line in result:
                raise ValueError("invalid or duplicate repository field")
            result[line]=lines[i+1]
    return result
with tarfile.open("visor.db", "r:gz") as t:
    found={}
    for m in t:
        if m.name.endswith("/desc"):
            if not m.isfile():
                raise ValueError("unexpected repository descriptor")
            d=parse(t.extractfile(m).read())
            n=d["%FILENAME%"]
            if n in found or n not in files:
                raise ValueError("unexpected or duplicate package filename")
            actual=digest(n)
            if (d["%SHA256SUM%"] != actual or not d.get("%PGPSIG%")
                    or base64.b64decode(d["%PGPSIG%"], validate=True) != pathlib.Path(n+".sig").read_bytes()):
                raise ValueError("package hash or embedded signature missing")
            found[n]={"name":d["%NAME%"],"version":d["%VERSION%"],"sha256":actual}
    if set(found)!=set(files):
        raise ValueError("incomplete repository metadata")
artifacts={}
for p in sorted(pathlib.Path(".").iterdir()):
    if not p.is_file() or p.is_symlink():
        raise ValueError("unexpected staged entry")
    artifacts[p.name]={"sha256":digest(p),"size":p.stat().st_size}
manifest={"schema":1,"signing_primary_fingerprint":fp,"source_commit":source,
          "created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "packages":found,"artifacts":artifacts}
with open("release-manifest.json","x",encoding="utf-8") as f:
    json.dump(manifest,f,indent=2,sort_keys=True)
    f.write("\n")
PY
gpg --local-user "$fingerprint" --detach-sign --output release-manifest.json.sig release-manifest.json
verify release-manifest.json.sig release-manifest.json
chmod 644 -- ./*
chmod 755 -- "$stage"
cd "$parent"
mv -T -n -- "$stage" "$output"
[[ ! -e $stage && -d $output && ! -L $output ]] || die 'output already exists'
printf '%s\n' "Verified signed repository staged at $output (not published)."

#!/usr/bin/env bash
# Reconstruct known files from audited history, with no physical disk access.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
git archive 8c8052719932c994c63bde9b27aaae04d8e2d29b archlinux/updates/system-package-files.txt | tar -xf - -C "$work"
while read -r source target mode; do
    case "$target" in
        */visor-readiness|*/visor-readiness.desktop) continue ;;
        */visor-guard) revision=cd329c367e576e972b9e78415ffa1ab722b37abf ;;
        *) revision=ee6a1edda0d991ced4641d1313ed8845a1636335 ;;
    esac
    install -Dm"$mode" /dev/null "$work/$target"
    git show "$revision:archlinux/$source" > "$work/$target"
done < "$work/archlinux/updates/system-package-files.txt"
sed -i 's/ro,nologreplay,/ro,rescue=nologreplay,/' "$work/usr/local/bin/visor-secure-update"
printf '\n' >> "$work/usr/local/bin/visor-secure-update"
git archive 87826fb317a350adc88127be3953a31be9de6851 archlinux/desktop | tar -xf - -C "$work"
mkdir "$work/home"
"$work/archlinux/desktop/stage.sh" "$work/home"
while read -r target mode; do
    install -Dm"$mode" "$work/home/$target" "$work/$target"
done < archlinux/updates/desktop-package-files.txt
if [[ $# == 1 ]]; then
    [[ $1 == /* && -d $1 ]]
    docker run --network none --rm --pull=never -v "$work:/fixture:ro" -v "$1:/packages:ro" \
        -v "$PWD/archlinux/updates:/qualification:ro" visor-readiness-native-test:20270101 \
        bash /qualification/test-release-upgrade.sh home enroll
    exit
fi
docker run -i --network none --rm --pull=never -v "$work:/fixture:ro" \
    -v "$PWD/archlinux/updates/audit-preview.py:/audit.py:ro" \
    visor-readiness-native-test:20270101 bash -se <<'CONTAINER'
test -f /.dockerenv
cd /fixture
cp -R usr/. /usr/
cp -R etc/. /etc/
printf 'ID=visor\nVARIANT_ID=home\n' > /etc/os-release
audit() { /audit.py --baseline ee6a1ed-guard0317-rescue-home "$@"; }
audit --plan > /tmp/plan
python3 -c 'import json; p=json.load(open("/tmp/plan")); assert p["dry_run"] and not p["execution_enabled"] and len(p["existing_conflicts"])==31 and len(p["new_paths"])==4'
test -z "$(find /var/lib -maxdepth 1 -name 'visor-preview-*')"
audit --backup
python3 -c 'from pathlib import Path; p="usr/local/bin/visor-secure-update"; assert (next(Path("/var/lib").glob("visor-preview-*"))/p).read_bytes()==Path(p).read_bytes()'
touch /usr/local/bin/visor-readiness
if audit --plan; then exit 1; fi
rm /usr/local/bin/visor-readiness
echo changed >> /usr/local/bin/visor-guard
if audit --backup; then exit 1; fi
test "$(find /var/lib -maxdepth 1 -name 'visor-preview-*' | wc -l)" = 1
echo 'PASS historical preview dry run, backup and conflicts'
CONTAINER

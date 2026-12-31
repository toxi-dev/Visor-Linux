# Update Cyphra on an earlier Visor installation

If **Visor Settings → Help → Cyphra Updates** is available, close the
browser and use that action. From Konsole run `visor-cyphra-update`.
The first check retrieves a signed release manifest. Review the version
and download size before continuing. Use your administrator account password
to install. The updater leaves browser profiles in your home directory.

## Add the updater to an earlier disk installation

These steps apply to Visor systems with a root-owned Cyphra Home or Public
installation in `/opt/Cyphra`. Live sessions need newer media. Back up
browser profiles first. Open Konsole and check which copy you have.

```bash
cat /opt/Cyphra/cyphra.json
command -v visor-cyphra-update
```

If the command already exists, run it directly. Otherwise use a trusted
copy of the [December 31 source](https://github.com/toxi-dev/Visor-Linux/tree/v2026.12.31-preview).
Review the two files below before installing them. They supply the updater
and the public keys it trusts. From the extracted source directory, run
these commands as your normal desktop user.

```bash
sudo install -Dm644 archlinux/browser/verify-release.py /usr/local/lib/visor/cyphra_release.py
sudo install -Dm755 archlinux/updates/visor-cyphra-update /usr/local/bin/visor-cyphra-update
visor-cyphra-update --check
```

After a successful check, close all Cyphra windows and run
`visor-cyphra-update`. A signature, file or edition mismatch stops the
upgrade. Keep the existing installation intact and investigate the error.
Do not make `/opt/Cyphra` writable by your desktop account.

These steps add only the browser updater. They leave the existing Plasma
desktop, boot configuration and installer alone. Run `visor-update`
separately for Arch packages.

## If Home still uses Firefox

For the earliest Home preview, use the [Cyphra Home Linux release](https://github.com/toxi-dev/Cyphra-Home/releases/tag/v0.9.3).
Save `Cyphra-Home-0.9.3-linux-x64.tar.gz` and `cyphra-update.json` in
the same new folder. From your trusted Visor source directory, run
the following commands, replacing the folder path if needed.

```bash
(
    set -e
    folder="$HOME/Downloads/CyphraHome"
    asset=Cyphra-Home-0.9.3-linux-x64.tar.gz
    python3 archlinux/browser/verify-release.py "$folder/$asset"
    cd "$folder"
    tar -xzf "$asset"
    ./Cyphra/install-linux
)
```

This installs for your account. Choose **Cyphra Home** in KDE System Settings
under **Default Applications → Web browser**. Keep Firefox until you've
checked your bookmarks and links. Use the per-user browser's update controls
for this installation. The system-wide Visor updater manages `/opt/Cyphra`
only.

# Switch an existing Home desktop to Cyphra

The first December 29 Home preview shipped Firefox. You can install
[Cyphra Home 0.9.1](https://github.com/toxi-dev/Cyphra-Home/releases/tag/v0.9.1)
just for your account and keep your files and current browser. No disk
installation is needed. This changes the browser only. Preview 2 images
already include Cyphra, so skip these steps there.

> [!WARNING]
> This version bundles an [older browser engine](../../archlinux/browser/README.md).
> Use an up-to-date browser for sensitive activity.

## Install for your account

Allow about 1.5 GiB of free space. Open Konsole as your regular user.
The commands below download the Linux archive from the publisher, check
the [same SHA-256 used by Visor](../../archlinux/browser/stage.sh) and run
the included installer. Run the entire block without sudo.

```bash
(
    set -eu
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    cd "$work"
    asset=Cyphra-Home-0.9.1-linux-x64.tar.gz
    curl -fL --proto '=https' -o "$asset" "https://github.com/toxi-dev/Cyphra-Home/releases/download/v0.9.1/$asset"
    echo "5b54d284998cccfe3381499031a96d9a24cad1d04813d92b5c6357a582fb604d  $asset" | sha256sum --check -
    tar -xzf "$asset"
    ./Cyphra/install-linux
)
```

Look for `OK` followed by the installation message. Stop if the checksum
fails. If Cyphra is already installed for your account, use its **Settings →
Updates**. The download and extraction directory is temporary.

## Make Cyphra Home your web browser

1. Open **System Settings → Default Applications**, or run
   `kcmshell6 componentchooser` in Konsole.
2. Select **Cyphra Home** under **Web browser** and apply your changes.
3. Run `xdg-open https://example.com` and confirm that Cyphra Home opens.
4. Right-click its running icon and pin it to the task manager. Unpin
   the old browser shortcut if you prefer.

We tested the switch in the earlier USB Live desktop with Firefox. Plasma
kept the new setting and opened the test link in Cyphra. On that image,
`xdg-settings` could still report Firefox for the per-user installation.
Check the actual link. Use **Open With** for local HTML files. To revert,
select your previous browser in Default Applications.

[Back to Visor Linux](../../README.md)

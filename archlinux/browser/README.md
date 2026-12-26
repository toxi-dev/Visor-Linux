# Cyphra on Visor Linux

Cybersecurity and Cybersecurity Lab include the [Cyphra Public 0.8.9 Linux
x86_64 release](https://github.com/toxi-dev/Cyphra/releases/tag/v0.8.9).
Home and USB Live use Firefox. [Cyphra Home](https://github.com/toxi-dev/Cyphra-Home)
is a separate browser and is not staged.

**Development builds only.** Cyphra 0.8.9 bundles [Gecko
158.0.1](https://github.com/toxi-dev/Cyphra/blob/v0.8.9/engine-lock.json).
[Mozilla lists security fixes in later versions](https://www.mozilla.org/en-US/security/known-vulnerabilities/firefox/).
Use a current browser for sensitive browsing until Cyphra ships an updated engine.

Plasma pins Cyphra in the taskbar and uses it for HTTP and HTTPS. The launcher
runs as the desktop user. The desktop entry offers Work, Personal, and Private
modes. Personal and Work use separate profiles in `~/.config/cyphra-public/`.

## Packaging and updates

The build checks the pinned SHA-256 in [stage.sh](stage.sh) before extraction,
including on cache hits. The 0.8.9 digest was checked against the signed
`cyphra-update.json` using the public edition key. To build from a local
archive, set `VISOR_CYPHRA_CACHE` to the directory containing the original
`Cyphra-Public-0.8.9-linux-x64.tar.gz`.

Visor installs the system copy under `/opt/Cyphra` as root. The [Linux
self-updater](https://github.com/toxi-dev/Cyphra/blob/v0.8.9/docs/public-updating.md)
expects a user-owned installation. Neither that updater nor `pacman -Syu`
updates this copy. Keep the system directory root-owned.

For a new release, download the Linux archive and its `cyphra-update.json`
into the same directory. From the repository root, verify the signature,
repository, version, file name, size and digest with Python 3.11+ and
`python-cryptography`. This maintenance check adds no packages to the image.

```bash
python3 archlinux/browser/verify-release.py /path/to/Cyphra-Public-0.8.9-linux-x64.tar.gz
```

The verifier prints the two values for `stage.sh`. A valid signature confirms
the release origin. Check the version and bundled engine separately before
updating the pin, running the profile checks and rebuilding both security
editions. Test the launcher in a live session and after installation.
Rebuilding an ISO leaves existing installations unchanged.

The runtime notices and engine lock are in `/opt/Cyphra`.
[Matching Cyphra source archive](https://github.com/toxi-dev/Cyphra/releases/download/v0.8.9/Cyphra-Public-0.8.9-source.zip) ·
[LibreWolf engine source archive](https://librewolf.dev/api/packages/librewolf/generic/librewolf-source/158.0.1-2/librewolf-158.0.1-2.source.tar.gz)

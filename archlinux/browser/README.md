# Cyphra on Visor Linux

| Browser | Linux release | Desktop entry | Profiles |
| --- | --- | --- | --- |
| Cyphra Home | [Home 0.9.3](https://github.com/toxi-dev/Cyphra-Home/releases/tag/v0.9.3) | `org.cyphra.home.desktop` | One everyday profile and a private window action |
| Cyphra Public | [Public 0.9.3](https://github.com/toxi-dev/Cyphra/releases/tag/v0.9.3) | `org.cyphra.browser.desktop` | Separate Personal and Work profiles and a private window action |

Home and USB Live use Cyphra Home. Cybersecurity, Cybersecurity Lab and
USB Lab use Cyphra Public. The first December 29 preview shipped Firefox
on Home and USB Live. A new ISO leaves existing installations unchanged.

Both editions bundle LibreWolf 162.0.1-1. The Home and Public archives
were checked against their independently pinned release keys. Check for
new upstream releases before using older media for sensitive browsing.

## How links open

Visor sets the HTTP and HTTPS defaults in `/etc/xdg/mimeapps.list`. The
upstream launcher accepts web addresses, so local HTML files keep their
own handler. Desktop users can override the default in Plasma settings.
Run `xdg-settings get default-web-browser` to check the active desktop entry.

The launcher runs as the desktop user. Home stores settings under
`~/.config/cyphra-home/`. Public uses `~/.config/cyphra-public/`. Launch
`cyphra --private-window` for a private window in either edition.

## Updating an installed browser

Close all Cyphra windows and open **Visor Settings → Help → Cyphra Updates**.
In Konsole use `visor-cyphra-update --check` to check only, or
`visor-cyphra-update` to review and install. The check contacts GitHub when
you ask for it. Live sessions only check the version. Boot a newer ISO
to refresh a live browser.

The updater checks a signed manifest against the installed edition's key.
After approval the desktop user downloads the release and checks its length
and SHA-256. A separate administrator step repeats verification offline,
checks the installed files and swaps the two directories under `/opt`.
It refuses downgrades and stops for unexpected local files or modifications.
It leaves user profiles and Plasma defaults alone. Back up profiles before
upgrading. A valid signature authenticates the release, without guaranteeing
that every site or download is safe.

## Packaging

The build calls [stage.sh](stage.sh) with an absolute image root, a download
cache and the browser edition (`home` or `public`). It checks the pinned SHA-256
before extraction, including on cache hits. To build offline, set
`VISOR_CYPHRA_CACHE` to a directory containing the corresponding Linux
archive. Include both archives when testing all profiles with real browsers.

Visor installs the system copy under `/opt/Cyphra` as root. The Linux
self-updaters for [Home](https://github.com/toxi-dev/Cyphra-Home/blob/v0.9.3/docs/home-updating.md)
and [Public](https://github.com/toxi-dev/Cyphra/blob/v0.9.3/docs/public-updating.md)
expect a user-owned installation. Neither those updaters nor `pacman -Syu`
update this copy. Keep the system directory root-owned.

## Verify a new release

Download the original Linux archive and its `cyphra-update.json` into a
separate folder for each browser. The manifests have the same filename.
From the repository root, run the matching command with Python 3.11+ and
OpenSSL. The on-demand updater uses the same verifier.

```bash
python3 archlinux/browser/verify-release.py home/Cyphra-Home-0.9.3-linux-x64.tar.gz
python3 archlinux/browser/verify-release.py public/Cyphra-Public-0.9.3-linux-x64.tar.gz
```

The verifier selects the pinned [Home key](https://github.com/toxi-dev/Cyphra-Home/blob/v0.9.3/editions/home.json)
or [Public key](https://github.com/toxi-dev/Cyphra/blob/v0.9.3/editions/public.json)
from the archive name. It checks the signature, repository, version, file
name, size and digest before printing the values for `stage.sh`. Check the
bundled engine separately. Update only the matching edition, run the
profile checks and test the launcher on live and installed systems.

The runtime notices and engine lock are in `/opt/Cyphra`.
[Home source](https://github.com/toxi-dev/Cyphra-Home/releases/download/v0.9.3/Cyphra-Home-0.9.3-source.zip) ·
[Public source](https://github.com/toxi-dev/Cyphra/releases/download/v0.9.3/Cyphra-Public-0.9.3-source.zip) ·
[LibreWolf engine source](https://librewolf.dev/api/packages/librewolf/generic/librewolf-source/162.0.1-1/librewolf-162.0.1-1.source.tar.gz)

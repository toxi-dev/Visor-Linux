# Cyphra on Visor Linux

| Browser | Linux release | Desktop entry | Profiles |
| --- | --- | --- | --- |
| Cyphra Home | [Home 0.9.1](https://github.com/toxi-dev/Cyphra-Home/releases/tag/v0.9.1) | `org.cyphra.home.desktop` | One everyday profile and a private window action |
| Cyphra Public | [Public 0.9.1](https://github.com/toxi-dev/Cyphra/releases/tag/v0.9.1) | `org.cyphra.browser.desktop` | Separate Personal and Work profiles and a private window action |

Home and USB Live use Cyphra Home. Cybersecurity, Cybersecurity Lab and
USB Lab use Cyphra Public. The first December 29 preview shipped Firefox
on Home and USB Live. A new ISO leaves existing installations unchanged.

**Development builds only.** Both [Home](https://github.com/toxi-dev/Cyphra-Home/blob/v0.9.1/engine-lock.json)
and [Public](https://github.com/toxi-dev/Cyphra/blob/v0.9.1/engine-lock.json)
bundle Gecko 158.0.1. [Mozilla lists security fixes in later versions](https://www.mozilla.org/en-US/security/known-vulnerabilities/firefox/).
Use a current browser for sensitive browsing until Cyphra ships an updated engine.

## How links open

Visor sets the HTTP and HTTPS defaults in `/etc/xdg/mimeapps.list`. The
upstream launcher accepts web addresses, so local HTML files keep their
own handler. Desktop users can override the default in Plasma settings.
Run `xdg-settings get default-web-browser` to check the active desktop entry.

The launcher runs as the desktop user. Home stores settings under
`~/.config/cyphra-home/`. Public uses `~/.config/cyphra-public/`. Launch
`cyphra --private-window` for a private window in either edition.

## Packaging and updates

The build calls [stage.sh](stage.sh) with an absolute image root, a download
cache and the browser edition (`home` or `public`). It checks the pinned SHA-256
before extraction, including on cache hits. To build offline, set
`VISOR_CYPHRA_CACHE` to a directory containing the corresponding Linux
archive. Include both archives when testing all profiles with real browsers.

Visor installs the system copy under `/opt/Cyphra` as root. The Linux
self-updaters for [Home](https://github.com/toxi-dev/Cyphra-Home/blob/v0.9.1/docs/home-updating.md)
and [Public](https://github.com/toxi-dev/Cyphra/blob/v0.9.1/docs/public-updating.md)
expect a user-owned installation. Neither those updaters nor `pacman -Syu`
update this copy. Keep the system directory root-owned.

## Verify a new release

Download the original Linux archive and its `cyphra-update.json` into a
separate folder for each browser. The manifests have the same filename.
From the repository root, run the matching command with Python 3.11+ and
`python-cryptography`. This maintenance check adds no packages to the image.

```bash
python3 archlinux/browser/verify-release.py home/Cyphra-Home-0.9.1-linux-x64.tar.gz
python3 archlinux/browser/verify-release.py public/Cyphra-Public-0.9.1-linux-x64.tar.gz
```

The verifier selects the pinned [Home key](https://github.com/toxi-dev/Cyphra-Home/blob/v0.9.1/editions/home.json)
or [Public key](https://github.com/toxi-dev/Cyphra/blob/v0.9.1/editions/public.json)
from the archive name. It checks the signature, repository, version, file
name, size and digest before printing the values for `stage.sh`. Check the
bundled engine separately. Update only the matching edition, run the
profile checks and test the launcher on live and installed systems.

The runtime notices and engine lock are in `/opt/Cyphra`.
[Home source](https://github.com/toxi-dev/Cyphra-Home/releases/download/v0.9.1/Cyphra-Home-0.9.1-source.zip) ·
[Public source](https://github.com/toxi-dev/Cyphra/releases/download/v0.9.1/Cyphra-Public-0.9.1-source.zip) ·
[LibreWolf engine source](https://librewolf.dev/api/packages/librewolf/generic/librewolf-source/158.0.1-2/librewolf-158.0.1-2.source.tar.gz)

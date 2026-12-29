# Shared by profile generation and post-build inspection.
# shellcheck disable=SC2034
resolve_edition() {
    local src=$1
    usb=0 security=0 lab=0
    case "$2" in
        home) edition_name=Home; edition_label=HOME ;;
        usb) edition_name='USB Live'; edition_label=USB; usb=1 ;;
        usb-lab) edition_name='USB Lab'; edition_label=ULAB; usb=1; security=1; lab=1 ;;
        cybersecurity) edition_name=Cybersecurity; edition_label=CYB; security=1 ;;
        cybersecurity-lab) edition_name='Cybersecurity Lab'; edition_label=LAB; security=1; lab=1 ;;
        *) printf 'Unknown Visor edition: %s\n' "$2" >&2; return 2 ;;
    esac
    manifests=("$src/editions/common.packages" "$src/updates/packages"
        "$src/browser/cyphra.packages" "$src/guard/packages")
    if (( usb )); then
        manifests+=("$src/live/packages" "$src/editions/usb-common.packages")
    else
        manifests+=("$src/installer/packages")
    fi
    if (( security )); then
        browser=public
        browser_desktop=org.cyphra.browser.desktop
        manifests+=("$src/editions/cybersecurity.packages")
    else
        browser=home
        browser_desktop=org.cyphra.home.desktop
        manifests+=("$src/editions/$2.packages")
    fi
    if (( lab )); then
        manifests+=("$src/editions/cybersecurity-lab.packages")
    fi
}

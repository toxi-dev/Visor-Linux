# Sourced by the offline preview and VM harnesses from the repository root.
[[ -n $work && -d $work ]] || exit 2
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

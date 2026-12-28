#!/bin/bash
# Keep the trial separate from every profile in the user's normal Chrome directory.
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077
cd -P -- "$(dirname "$0")"
chrome="/Applications/Google Chrome.app"
profile="$HOME/Library/Application Support/MaskGrove/ChromePrototype"
[[ -d "$chrome" ]] || { echo "Google Chrome richiesto / Google Chrome required"; exit 1; }
[[ ! -L "${profile%/*}" && ! -L "$profile" && -f Chrome/manifest.json ]] || exit 1
/bin/bash ./chrome-host.sh install --user-data-dir "$profile" >/dev/null
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-en}}}" in
    it*) echo 'Chrome separato per MaskGrove. Apri una pagina web e premi ⌘⇧Y. Se manca l’estensione, segui la guida README.md.' ;;
    *) echo 'Separate Chrome for MaskGrove. Open a web page and press ⌘⇧Y. If the extension is missing, see README.md.' ;;
esac
open -na "$chrome" --args --user-data-dir="$profile" --no-first-run \
    --no-default-browser-check --disable-sync --new-window about:blank

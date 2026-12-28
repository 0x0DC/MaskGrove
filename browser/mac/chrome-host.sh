#!/bin/bash
# Register only this copy of MaskGrove for the current macOS user.
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077

message() {
    case "${LC_ALL:-${LC_MESSAGES:-${LANG:-en}}}" in
        it*) printf '%s\n' "$1" ;;
        *)   printf '%s\n' "$2" ;;
    esac
}
fail() { message "$@" >&2; exit 1; }
usage() {
    fail "Uso: chrome-host.sh install|uninstall [--user-data-dir /percorso]" \
         "Usage: chrome-host.sh install|uninstall [--user-data-dir /path]"
}

action=${1:-}
case "$action" in install|uninstall) shift ;; *) usage ;; esac
case $# in
    0) profile="$HOME/Library/Application Support/Google/Chrome" ;;
    2) [[ $1 == --user-data-dir ]] || usage; profile=$2 ;;
    *) usage ;;
esac
while [[ "$profile" == */ ]]; do profile=${profile%/}; done
[[ "$profile" == /* ]] || usage

cd -P -- "$(dirname "$0")"
app="$PWD/MaskGrove.app"
host="$app/Contents/Frameworks/maskgrove-chrome"
name=io.github.0x0dc.maskgrove.chrome
hosts="$profile/NativeMessagingHosts"
manifest="$hosts/$name.json"

# Leave registrations for other installs, including broken links, untouched.
conflict() {
    fail "Registrazione sconosciuta o collegamento simbolico. Nessuna modifica." \
         "Unrecognized registration or symbolic link. Nothing changed."
}
[[ ! -L "$profile" && ! -L "$hosts" && ! -L "$manifest" ]] || conflict
[[ ! -e "$manifest" || -f "$manifest" ]] || conflict

if [[ $action == install ]]; then
    [[ ! -L "$app" && ! -L "$app/Contents" && ! -L "$app/Contents/Frameworks" &&
       -f "$host" && -x "$host" && ! -L "$host" ]] &&
        [[ "$(plutil -extract CFBundleIdentifier raw -o - "$app/Contents/Info.plist")" == "$name" ]] &&
        codesign --verify --deep --strict "$app" ||
        fail "MaskGrove.app mancante, incompleta o con firma non valida." \
             "MaskGrove.app is missing, incomplete or has an invalid signature."
    mkdir -p "$hosts"
elif [[ ! -e "$manifest" ]]; then
    message "Collegamento già rimosso." "Connection already removed."
    exit 0
fi

# Deterministic bytes let us recognize exactly our own manifest on removal.
[[ "$host" != *[[:cntrl:]]* ]] || fail "Percorso non valido." "Invalid path."
path=${host//\\/\\\\}
path=${path//\"/\\\"}
work=$(mktemp -d "$hosts/.maskgrove.XXXXXXXX")
trap 'rm -f "$work/host.json"; rmdir "$work"' EXIT
cat > "$work/host.json" <<JSON
{
  "name": "$name",
  "description": "MaskGrove for Chrome",
  "type": "stdio",
  "path": "$path",
  "allowed_origins": ["chrome-extension://dgnmjoeplpggokenmkieohkcdmkkdbpb/"]
}
JSON
[[ "$(plutil -extract path raw -o - "$work/host.json")" == "$host" ]] ||
    fail "Percorso non valido." "Invalid path."

if [[ -e "$manifest" ]]; then
    cmp -s "$work/host.json" "$manifest" || conflict
    if [[ $action == uninstall ]]; then
        rm "$manifest"
        message "Collegamento rimosso. Rimuovi l’estensione da chrome://extensions." \
                "Connection removed. Remove the extension in chrome://extensions."
        exit 0
    fi
elif [[ $action == install ]]; then
    # Exclusive publication on the same filesystem, without replacing an existing file.
    ln -h "$work/host.json" "$manifest"
fi
message "MaskGrove collegato. In chrome://extensions attiva la modalità sviluppatore e carica la cartella Chrome come estensione non pacchettizzata." \
        "MaskGrove connected. In chrome://extensions enable Developer mode and use Load unpacked to select the Chrome folder."

#!/bin/bash
set -eu
cd -P -- "$(/usr/bin/dirname "$0")"
profile="$HOME/Library/Application Support/MaskGrove/ChromePrototype"
[[ ! -L "${profile%/*}" ]] || exit 1
exec /bin/bash ./chrome-host.sh uninstall --user-data-dir "$profile"

#!/bin/bash
set -eu
cd -P -- "$(/usr/bin/dirname "$0")"
exec /bin/bash ./chrome-host.sh uninstall "$@"

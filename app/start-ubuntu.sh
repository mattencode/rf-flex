#!/bin/sh
# Start RF-FLEX CPS from this folder, without installing it
cd "$(dirname "$0")" || exit 1
exec python3 rfflex_cps.py "$@"

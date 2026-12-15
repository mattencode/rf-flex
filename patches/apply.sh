#!/bin/sh
# SPDX-License-Identifier: MIT
# Apply the RF-FLEX patches to a RadioFoundry checkout. Run it in the checkout, with a git user name set.
set -e
here=$(cd "$(dirname "$0")" && pwd)
git am -3 "$here"/*.patch
# FLEX joins the FEATURES list here and not in a patch: RadioFoundry changes that list often, and a patch line there
# would conflict with each change
if ! grep -q '^FEATURES := FLEX ' config/features.mk; then
	sed -i 's/^FEATURES := /FEATURES := FLEX /' config/features.mk
	grep -q '^FEATURES := FLEX ' config/features.mk
	git commit -q -m "RF-FLEX: FLEX in the FEATURES list" config/features.mk
fi

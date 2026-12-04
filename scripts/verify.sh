#!/usr/bin/env bash
# Verification entry point. See scripts/verify.py for levels and evidence output.
#   scripts/verify.sh fast        # during development
#   scripts/verify.sh full        # before declaring a feature done / opening a PR
#   scripts/verify.sh security    # before release
#   scripts/verify.sh migrations  # review all DB migrations
set -euo pipefail
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/verify.py" "$@"

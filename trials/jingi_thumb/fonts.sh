#!/usr/bin/env bash
# 新しいサムネに使う2書体 (どちらもOFL)。中身のSHAが一致した時だけ使う
set -euo pipefail
D=$1; mkdir -p "$D"
get() { # path sha dest
  for i in 1 2 3 4; do
    curl -fsSL --connect-timeout 20 --max-time 180 -o "$D/$3" "https://raw.githubusercontent.com/google/fonts/main/ofl/$1" \
      && [ "$(git hash-object --no-filters "$D/$3")" = "$2" ] && { echo "font ok $3"; return 0; }
    echo "font retry $3 $(git hash-object --no-filters "$D/$3" 2>/dev/null || true)" >&2; sleep $((i*4))
  done
  curl -fsSL --retry 3 -H "Accept: application/vnd.github.raw+json" -o "$D/$3" "https://api.github.com/repos/google/fonts/git/blobs/$2" \
    && [ "$(git hash-object --no-filters "$D/$3")" = "$2" ] && { echo "font ok $3 (blob)"; return 0; }
  echo "::error::font $3"; return 1
}
get "notoserifjp/NotoSerifJP%5Bwght%5D.ttf" bd98d809e02880e32f20f1f2a91ef97854f52f57 NotoSerifJP.ttf
get "notosansjp/NotoSansJP%5Bwght%5D.ttf" cdd8f083c1f5928ff3361f8cda4d3fc9462cbe89 NotoSansJP.ttf

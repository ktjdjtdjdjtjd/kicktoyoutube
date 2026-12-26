#!/usr/bin/env bash
# 焼き込みに使うフォントを fonts/ へ取得し、git blob SHA で検証する (各ワークフロー共通)。
#
# raw.githubusercontent.com は時々 503/429 を返す。process は burn を10本以上並べ、
# 1本でも落ちると fail-fast で全部止まるため、1回の失敗で諦めない:
#   1. 間隔を空けて取り直す
#   2. それでもだめなら GitHub の blob API (別の窓口) から同じ SHA の中身を取る
# どちらで取っても SHA が一致しなければ使わない。
#
# 環境変数: FONT_URL, FONT_BLOB_SHA (必須) / EMOJI_FONT_URL, EMOJI_FONT_BLOB_SHA (任意)
#           GH_TOKEN (任意。blob API の回数制限を緩めるため)
set -euo pipefail

ATTEMPTS=${FONT_FETCH_ATTEMPTS:-6}
BASE_DELAY=${FONT_FETCH_DELAY:-5}

verify() { [ -s "$1" ] && [ "$(git hash-object --no-filters "$1")" = "$2" ]; }

fetch() { # url sha dest
  local url=$1 sha=$2 dest=$3 tmp="$3.part" i repo
  verify "$dest" "$sha" && return 0
  for ((i = 1; i <= ATTEMPTS; i++)); do
    if curl -fsSL --connect-timeout 20 --max-time 120 -o "$tmp" "$url"; then
      if verify "$tmp" "$sha"; then mv "$tmp" "$dest"; echo "font ok: $dest (try $i)"; return 0; fi
      echo "font hash mismatch: $dest (try $i)" >&2
    fi
    if ((i < ATTEMPTS)); then sleep $((BASE_DELAY * i + RANDOM % 5)); fi
  done
  repo=$(sed -E 's#^https://raw\.githubusercontent\.com/([^/]+/[^/]+)/.*#\1#' <<<"$url")
  echo "raw fetch failed $ATTEMPTS times — trying the blob API ($repo)" >&2
  local auth=()
  [ -n "${GH_TOKEN:-}" ] && auth=(-H "Authorization: Bearer $GH_TOKEN")
  if curl -fsSL --retry 3 --retry-all-errors --connect-timeout 20 --max-time 120 "${auth[@]}" \
      -H "Accept: application/vnd.github.raw+json" \
      -o "$tmp" "https://api.github.com/repos/$repo/git/blobs/$sha" && verify "$tmp" "$sha"; then
    mv "$tmp" "$dest"; echo "font ok: $dest (blob API)"; return 0
  fi
  rm -f "$tmp"
  echo "::error::could not fetch $dest" >&2
  return 1
}

mkdir -p fonts
fetch "$FONT_URL" "$FONT_BLOB_SHA" fonts/BIZUDPGothic-Regular.ttf
if [ -n "${EMOJI_FONT_URL:-}" ]; then
  fetch "$EMOJI_FONT_URL" "$EMOJI_FONT_BLOB_SHA" fonts/NotoColorEmoji.ttf
fi

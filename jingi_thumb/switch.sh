#!/usr/bin/env bash
# main の jingi_thumb/switch を読む。on の時だけ新しいサムネを使う。3回読めない時は使わない
for k in 1 2 3; do
  v=$(timeout 15 gh api -H "Accept: application/vnd.github.raw+json" "repos/$GITHUB_REPOSITORY/contents/jingi_thumb/switch?ref=main" 2>/dev/null | tr -d '[:space:]')
  case "$v" in on|off) echo "$v"; exit 0;; esac; sleep 3
done

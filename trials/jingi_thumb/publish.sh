#!/usr/bin/env bash
# 結果を jingi-thumb-trial-out ブランチに置く。main には書かない。
# そのまま見えるのは、出来たサムネと料金の記録だけ。途中のコマや文字起こしは暗号にする (個人の情報が写っているかもしれないため)
set -euo pipefail
G=$1; B=jingi-thumb-trial-out; R="run-$GITHUB_RUN_ID"; T=$(mktemp -d); HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$G" "$G/now"
for p in 0:KYEsXpfe6yY 1:ZO6vSNw4ocM 2:yul2oHs4y2E 3:uYGeo1EuL-0 4:mpCu9AaaaZ8 5:QIaewCHJky8; do   # 見比べ用の、今のサムネ
  curl -fsSL --max-time 30 -o "$G/now/${p%%:*}.jpg" "https://i.ytimg.com/vi/${p#*:}/maxresdefault.jpg" || curl -fsSL --max-time 30 -o "$G/now/${p%%:*}.jpg" "https://i.ytimg.com/vi/${p#*:}/hqdefault.jpg" || echo "no thumb $p"
done
tar czf "$T/all.tgz" -C "$G" .
openssl cms -encrypt -binary -stream -aes-256-cbc -outform DER -in "$T/all.tgz" -out "$T/detail.bin" "$HERE/cert.pem"
git config user.name "github-actions[bot]"; git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
if git fetch -q --depth 1 origin "$B"; then git worktree add -q "$T/w" FETCH_HEAD; else git worktree add -q --detach "$T/w"; (cd "$T/w" && git checkout -q --orphan "$B-new" && git rm -rfq .); fi
cd "$T/w"; mkdir -p "$R"; cp "$T/detail.bin" "$R/"
O="$OLDPWD/$G/jt-out"
if [ -d "$O" ]; then for d in "$O"/*/; do [ -f "$d/thumb.jpg" ] && cp "$d/thumb.jpg" "$R/$(basename "$d").jpg"; done; [ -f "$O/料金.json" ] && cp "$O/料金.json" "$R/cost.json"; fi
git add -A; git commit -qm "試作の結果 $R"; git push -q origin "HEAD:refs/heads/$B"; echo "pushed $R"

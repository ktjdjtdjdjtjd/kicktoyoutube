#!/usr/bin/env bash
# 記録を jingi-thumbs ブランチに置く。main には書かない (main への push は常駐の watch を動かすため)
set -euo pipefail
[ -f jt/used.json ] || { echo "投稿していないので記録なし"; exit 0; }
B=${JT_BRANCH:-jingi-thumbs}; RUN="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"; T=$(mktemp -d)
g() { git -c user.name=kick-archive-bot -c user.email=actions@users.noreply.github.com "$@"; }
for k in 1 2 3 4; do
  rm -rf "$T/w"; git worktree prune
  if g fetch -q --depth 1 origin "+refs/heads/$B:refs/jt/out"; then g worktree add -q --detach "$T/w" refs/jt/out
  else g worktree add -q --detach "$T/w"; (cd "$T/w" && g checkout -q --orphan "jt-new-$RANDOM" && g rm -rfq .); fi
  python jingi_thumb/record.py --meta out/meta.json --jt jt --red thumb.jpg --work "$T/w" --run "$RUN"
  (cd "$T/w" && g add -A && { g diff --cached --quiet && exit 0; g commit -qm "サムネの記録 $GITHUB_RUN_ID" && g push -q origin "HEAD:refs/heads/$B"; }) && { echo "recorded on $B"; exit 0; }
  sleep $((k*5))
done
exit 1

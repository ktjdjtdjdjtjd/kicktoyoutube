#!/usr/bin/env bash
# sw/ (jingi-thumb-swap ブランチ) を保存する。保存できなければ失敗にして、付け替えに進ませない
set -euo pipefail
cd sw; git add -A; git diff --cached --quiet && { echo "変わりなし"; exit 0; }
git -c user.name=kick-archive-bot -c user.email=actions@users.noreply.github.com commit -qm "$1"
for k in 1 2 3 4 5; do git push -q origin HEAD:jingi-thumb-swap && { echo "保存した: $1"; exit 0; }; sleep $((k*4)); git fetch -q origin jingi-thumb-swap; git -c user.name=kick-archive-bot -c user.email=actions@users.noreply.github.com rebase -q FETCH_HEAD || git rebase --abort; done
exit 1

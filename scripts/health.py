"""1日1回の健康診断 (claude_health.yml から実行)。

失敗扱いにならない異常(例: 2026-12 の Kick API 変更で公開VODが skipped-subonly と
誤記録された件)も拾うため、Actions の結果と state 台帳の両方を見る。
異常があれば --out にMarkdownの所見を書き、GITHUB_OUTPUT に anomalies=true を出す。
判定は機械的に行い、原因調査だけを Claude に任せる (異常が無い日は Claude を呼ばない)。
"""
import argparse
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_DIR = Path("state")
WATCHED = ["process", "shorts_prep", "chapters", "burnonly", "watch", "top10", "maintenance"]
SKIP_ALERT = 2         # 26h以内の skipped-* がこれ以上なら異常 (同じskipを翌日また報告しない窓)
FAIL_HOURS = 30       # cron の遅れで隙間が出ないよう1日より少し広く見る
WATCH_MAX_HOURS = 6.5  # 常駐watchの1runは5.5h巡回。これを超えて動いていればハング
STUCK_HOURS = 12       # dispatched のまま動かない上限
WATCH_GAP_HOURS = 2    # 常駐watchが止まったとみなす空白


def parse(ts):
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def check_states(states, now):
    found = []
    recent_skips = [s for s in states
                    if str(s.get("status", "")).startswith("skipped")
                    and (parse(s.get("marked_at") or s.get("updated_at")) or now - timedelta(days=99)) > now - timedelta(hours=26)]
    if len(recent_skips) >= SKIP_ALERT:
        found.append(f"26時間以内に skipped が {len(recent_skips)} 件: " + ", ".join(
            f"{s.get('slug')}/{str(s.get('uuid'))[:8]}={s.get('status')}" for s in recent_skips))
    for s in states:
        st = str(s.get("status", ""))
        ts = parse(s.get("updated_at") or s.get("dispatched_at") or s.get("marked_at"))
        if st.startswith("dispatched") and ts and now - ts > timedelta(hours=STUCK_HOURS):
            found.append(f"{STUCK_HOURS}時間以上 dispatched のまま: {s.get('slug')}/{str(s.get('uuid'))[:8]}")
        if st.startswith("needs-review") and ts and now - ts < timedelta(hours=48):
            found.append(f"needs-review になった: {s.get('slug')}/{str(s.get('uuid'))[:8]} {s.get('review_reason', '')}")
    return found


def check_runs(runs, now):
    found = []
    for r in runs:
        created = parse(r.get("createdAt"))
        if r.get("workflowName") in WATCHED and r.get("conclusion") == "failure" \
                and created and now - created < timedelta(hours=FAIL_HOURS):
            found.append(f"失敗: {r['workflowName']} run {r.get('databaseId')} ({r.get('displayTitle', '')})")
    watch = [r for r in runs if r.get("workflowName") == "watch"]
    hung = [r for r in watch if r.get("status") != "completed"
            and now - (parse(r.get("createdAt")) or now) > timedelta(hours=WATCH_MAX_HOURS)]
    if hung:
        found.append(f"常駐watchが{WATCH_MAX_HOURS}時間を超えて動き続けている (ハングの可能性): run {hung[0].get('databaseId')}")
    alive = any(r.get("status") != "completed" and r not in hung for r in watch) or any(
        (parse(r.get("createdAt")) or now - timedelta(days=99)) > now - timedelta(hours=WATCH_GAP_HOURS) for r in watch)
    if not alive:
        found.append(f"常駐watchが{WATCH_GAP_HOURS}時間以上動いていない (自己再起動の連鎖が切れた可能性)")
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="health.md")
    a = ap.parse_args()
    now = datetime.now(timezone.utc)
    states, broken = [], []
    for p in STATE_DIR.glob("*.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            states.append(d) if isinstance(d, dict) else broken.append(p.name)
        except Exception:
            broken.append(p.name)
    runs = []
    for wf in WATCHED:  # ワークフローごとに取る (全体の直近N件だと多いものに押し出される)
        runs += json.loads(subprocess.run(
            ["gh", "run", "list", "-w", f"{wf}.yml", "-L", "40", "--json",
             "databaseId,workflowName,status,conclusion,createdAt,displayTitle"],
            check=True, capture_output=True, text=True).stdout)
    found = check_states(states, now) + check_runs(runs, now)
    if broken:
        found.append(f"読めない state ファイル {len(broken)} 件: {', '.join(broken[:5])}")
    Path(a.out).write_text("\n".join(f"- {f}" for f in found) + "\n", encoding="utf-8")
    print("\n".join(found) or "no anomalies")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"anomalies={'true' if found else 'false'}\n")


if __name__ == "__main__":
    main()

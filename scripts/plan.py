"""process の第1段: VODメタ解決 + チャット全量DL + エモート取得/蓄積 + セグメント計画。

    python plan.py <slug> <uuid> --out out/ [--config config.json] [--limit-windows N]

出力:
  out/meta.json  … title / duration_s / start_time / channel_id / url / segments
  out/chat.jsonl … 生ログ (rel秒, content。エモートマーカー保持)
  out/emotes/    … この配信で使われたエモートPNG (burnジョブへartifactで渡す)
  emotes/        … リポジトリ直下の蓄積用キャッシュ (コミットして永続化)
GITHUB_OUTPUT があれば matrix / title / duration_s / date を書き込む。
"""
import argparse
import json
import hashlib
import math
import os
import shutil
import sys
from pathlib import Path

import kick_api
import chat_fetch
import twitch_chat_fetch
import emotes as emotes_mod


def plan_segments(duration_s, segment_seconds, merge_short_tail=True):
    """[{'idx':0,'start':0,'end':5400}, ...]。通常は20分未満の端数を併合。"""
    n = max(1, math.ceil(duration_s / segment_seconds))
    segs = []
    for i in range(n):
        start = i * segment_seconds
        end = min((i + 1) * segment_seconds, duration_s)
        segs.append({"idx": i, "start": start, "end": end})
    if merge_short_tail and len(segs) >= 2 and (segs[-1]["end"] - segs[-1]["start"]) < 1200:
        segs[-2]["end"] = segs[-1]["end"]
        segs.pop()
    return segs


def resolve_meta(slug, uuid):
    """URLのuuidが旧v4(=一覧のvideo.uuid)でも新v7(=web.kick.comのid)でも解決する。
    v2一覧エントリの source (m3u8) を必ず拾う (yt-dlpのkick抽出器はv7 uuidで404するため)。"""
    videos = kick_api.get_channel_videos(slug)
    entry = next((v for v in videos if (v.get("video") or {}).get("uuid") == uuid), None)
    web = None
    if entry is None:
        ch = kick_api.get_channel(slug)
        if not ch:
            raise RuntimeError(f"channel not found: {slug}")
        web = kick_api.get_video_meta_web(ch["id"], uuid)
        if not web:
            raise RuntimeError(f"video not found: {slug}/{uuid}")
        ws = chat_fetch.parse_dt(web["start_time"])
        for v in videos:
            try:
                vs = chat_fetch.parse_dt(v["start_time"])
            except Exception:
                continue
            if abs((vs - ws).total_seconds()) < 120:
                entry = v
                break
    if entry is None and web is None:
        raise RuntimeError(f"video not found: {slug}/{uuid}")
    meta = {}
    if web:
        meta = {
            "title": web.get("title") or uuid,
            "duration_s": float(web.get("duration") or 0),
            "start_time": web.get("start_time"),
            "channel_id": (web.get("channel") or {}).get("id"),
            "is_live": bool(web.get("is_live")),
            "source": None,
        }
    if entry:
        meta.update({
            "title": entry.get("session_title") or meta.get("title") or uuid,
            "duration_s": (entry.get("duration") or 0) / 1000.0,
            "start_time": entry.get("start_time"),
            "channel_id": entry.get("channel_id") or meta.get("channel_id"),
            "is_live": bool(entry.get("is_live")),
            "source": entry.get("source"),
        })
    if not meta.get("source"):
        # 2026-12〜 v2一覧の source が空・旧 /api/v1/video も廃止(405)。
        # web.kick.com の詳細 recording_url (m3u8) を使う。v4 uuid なら開始時刻で v7 id を引く。
        if web is None and meta.get("channel_id"):
            es = chat_fetch.parse_dt(meta["start_time"])
            for w in kick_api.get_channel_videos_web(meta["channel_id"]):
                try:
                    if abs((chat_fetch.parse_dt(w["start_time"]) - es).total_seconds()) < 120:
                        web = kick_api.get_video_meta_web(meta["channel_id"], w["id"])
                        break
                except Exception:
                    continue
        meta["source"] = (web or {}).get("recording_url") or None
    return meta


def resolve_meta_twitch(uuid):
    """TwitchのVOD単体メタをkick_apiのresolve_meta()と同じ形へ整形する。
    yt-dlpがwatch URLをそのまま扱えるため、sourceはURL文字列でよい
    (kickのようなm3u8解決は不要)。"""
    v = twitch_chat_fetch.get_video_meta(uuid)
    if not v:
        raise RuntimeError(f"twitch video not found: {uuid}")
    return {
        "title": v.get("title") or uuid,
        "duration_s": float(v.get("lengthSeconds") or 0),
        "start_time": v.get("publishedAt"),
        "channel_id": (v.get("owner") or {}).get("login"),
        "is_live": (v.get("broadcastType") or "").upper() == "LIVE",
        "source": f"https://www.twitch.tv/videos/{uuid}",
    }


def resolve_meta_any(slug, uuid, cfg=None, config_path="config.json"):
    """slug の platform 設定を見て kick / twitch のメタ解決へ振り分ける。
    呼び出し側が cfg を持っていないときは config.json を自前で読む。"""
    if cfg is None:
        cfg = kick_api.load_config(config_path)
    platform = resolve_platform(cfg, slug)
    return resolve_meta_twitch(uuid) if platform == "twitch" else resolve_meta(slug, uuid)



def resolve_platform(cfg, slug):
    """slug ごとの platform を解決する。"""
    return (cfg.get("channel_settings", {}).get(slug) or {}).get("platform", "kick")


def gh_output(key, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as f:
        if "\n" in str(value):
            f.write(f"{key}<<__EOF__\n{value}\n__EOF__\n")
        else:
            f.write(f"{key}={value}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("uuid")
    ap.add_argument("--out", default="out")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--limit-windows", type=int, default=0,
                    help="スモークテスト用: チャット取得をN窓(5秒/窓)に制限")
    ap.add_argument("--trial-mode", choices=("true", "false"), default="false")
    a = ap.parse_args()
    cfg = kick_api.load_config(a.config)
    platform = resolve_platform(cfg, a.slug)
    trial_mode = a.trial_mode == "true"
    if trial_mode and (a.slug != "zingisukan2525" or platform != "kick" or a.limit_windows):
        raise ValueError("trial mode requires full zingisukan2525 Kick archive and comments")
    outdir = Path(a.out)
    outdir.mkdir(parents=True, exist_ok=True)

    meta = resolve_meta_any(a.slug, a.uuid, cfg)
    if meta["is_live"]:
        raise RuntimeError("VOD is still live — abort")
    if meta["duration_s"] <= 0:
        raise RuntimeError("duration is 0 — VOD not finalized yet")
    if not meta.get("source"):
        if trial_mode:
            raise RuntimeError("trial archive has no downloadable source; state was not changed")
        # source無し = サブスク限定等でDL不能。台帳に記録して静かに終える
        # (失敗のまま放置すると2〜12時間おきに永遠に再投入されるため)
        from datetime import datetime, timezone
        from repo_state import STATE_DIR, commit_paths
        STATE_DIR.mkdir(exist_ok=True)
        p = STATE_DIR / f"{a.uuid}.json"
        prev = {}
        if p.exists():
            try:
                prev = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                prev = {}
        prev.update({"slug": a.slug, "uuid": a.uuid,
                     "title": meta.get("title") or a.uuid,
                     "start_time": str(meta.get("start_time") or ""),
                     "duration_s": meta.get("duration_s"),
                     "status": "skipped-subonly",
                     "marked_at": datetime.now(timezone.utc).isoformat()})
        p.write_text(json.dumps(prev, ensure_ascii=False, indent=2),
                     encoding="utf-8")
        commit_paths([p], f"state: {a.uuid[:8]} -> skipped-subonly", fatal=False)
        gh_output("skip", "true")
        gh_output("matrix", "[]")
        print("source unavailable (subscriber-only?) — skip", file=sys.stderr)
        return
    gh_output("skip", "false")
    print(f"title={meta['title']} duration={meta['duration_s']}s "
          f"channel_id={meta['channel_id']} start={meta['start_time']}", file=sys.stderr)

    coverage = {}
    chat_dur = meta["duration_s"]
    if a.limit_windows:
        chat_dur = min(chat_dur, a.limit_windows * 5)
    if platform == "twitch":
        # Twitchはエモート合成非対応 (ponytail: プレーンテキストのまま表示。既存の
        # danmakuパイプラインはテキストのみでも動くため機能的な支障はない)
        msgs = twitch_chat_fetch.fetch_comments(a.uuid, max_seconds=chat_dur)
    else:
        start_dt = chat_fetch.parse_dt(meta["start_time"])
        msgs = chat_fetch.fetch_all_chat(
            meta["channel_id"], start_dt, chat_dur,
            workers=1 if trial_mode else cfg.get("chat_workers", 8), keep_emotes=True,
            strict=trial_mode, coverage_out=coverage if trial_mode else None)
    with open(outdir / "chat.jsonl", "w", encoding="utf-8") as f:
        for rel, content in msgs:
            f.write(json.dumps({"rel": rel, "content": content}, ensure_ascii=False) + "\n")

    if trial_mode:
        if coverage.get('complete') is not True: raise RuntimeError('Trial chat coverage missing')
        coverage['kickId'] = a.uuid
        digest = hashlib.sha256()
        with (outdir / 'chat.jsonl').open('rb') as chatfile:
            for chunk in iter(lambda: chatfile.read(1024*1024), b''): digest.update(chunk)
        coverage['chatJSONLDigest'] = 'sha256:'+digest.hexdigest()
        (outdir / 'chat-coverage.json').write_text(json.dumps(coverage), encoding='utf8')

    if platform == "twitch":
        pass  # Kick専用エモートDL/蓄積はスキップ (Twitchエモートは非対応)
    else:
        # エモート: リポジトリ直下 emotes/ に蓄積DL → 今回使う分を out/emotes/ へコピー
        ids = emotes_mod.collect_ids(msgs)
        added = emotes_mod.download_missing(ids, "emotes", session=kick_api.session())
        seg_emotes = outdir / "emotes"
        seg_emotes.mkdir(exist_ok=True)
        for eid in ids:
            src = emotes_mod.find_file("emotes", eid)
            if src:
                shutil.copy2(src, seg_emotes / src.name)
        if added and not trial_mode:
            try:
                from repo_state import commit_paths
                commit_paths(["emotes"], f"emotes: add {len(added)} ({a.slug}/{a.uuid[:8]})",
                             fatal=False)
            except Exception as e:
                print(f"emote commit skipped: {e}", file=sys.stderr)

    # BridgeClipでは各動画とコメントJSONが同じ厳密な1時間窓である必要がある。
    # 他チャンネルの90分分割・短い末尾の併合は従来どおり維持する。
    is_zingisukan = a.slug == "zingisukan2525" and platform == "kick"
    segments = plan_segments(
        meta["duration_s"], 3600 if is_zingisukan else cfg.get("segment_seconds", 5400),
        merge_short_tail=not is_zingisukan)
    date = str(meta["start_time"])[:10]
    meta_out = {
        "slug": a.slug,
        "uuid": a.uuid,
        "url": (f"https://www.twitch.tv/videos/{a.uuid}" if platform == "twitch"
                else f"https://kick.com/{a.slug}/videos/{a.uuid}"),
        "source": meta.get("source"),
        "title": meta["title"],
        "duration_s": meta["duration_s"],
        "start_time": meta["start_time"],
        "channel_id": meta["channel_id"],
        "date": date,
        "segments": segments,
        "n_messages": len(msgs),
    }
    if trial_mode:
        coverage_bytes = (outdir / 'chat-coverage.json').read_bytes()
        meta_out['chatCoverageRequired'] = True
        meta_out['chatCoverage'] = {'complete':True, 'coverageKind':'successful-api-windows',
            'expectedWindows':coverage['expectedWindows'], 'successfulWindows':coverage['successfulWindows'],
            'durationSeconds':chat_dur, 'kickId':a.uuid, 'chatJSONLDigest':coverage['chatJSONLDigest'],
            'receiptDigest':'sha256:'+hashlib.sha256(coverage_bytes).hexdigest(),
            'capWarnings':sum(bool(w.get('warnings')) for w in coverage['windows']), 'allApiMessagesGuarantee':False}
    (outdir / "meta.json").write_text(
        json.dumps(meta_out, ensure_ascii=False, indent=2), encoding="utf-8")

    gh_output("matrix", json.dumps(segments))
    gh_output("title", meta["title"])
    gh_output("date", date)
    gh_output("duration_s", str(meta["duration_s"]))
    print(json.dumps(meta_out, ensure_ascii=False))


if __name__ == "__main__":
    main()







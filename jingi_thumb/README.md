# ジンギスカンの新しいサムネ

`process.yml` の `jingi_thumb` ジョブが、焼き込みと並べて作る。投稿の直前に `jingi_thumb_take` が受け取り、`yt_upload.py --new-thumbs jt` が本ごとに付ける。

- 作れない、時間切れ、料金の上限、本数が合わない、のどれでも、その本は今の赤いサムネ（`scripts/thumbnail.py`）になる。投稿は止まらない
- **前に戻す**: Actions の `jingi_thumb_switch` で Run workflow を押す（`switch` が `off` になる）
- 結果の記録と画像: `jingi-thumbs` ブランチ
- 確かめ: Actions の `jingi_thumb_trial`（YouTubeには送らない）。1枚あたりの料金の上限は12円、ふだんは約3円

`slots.py` 枠と山 / `prep.py` 文字起こし / `scene.py` 場面と言葉 / `frames.py` コマ選び / `look.py` `layout.py` 見た目 / `money.py` 料金の上限 / `make.py` 全体 / `record.py` 記録

## 公開済みの動画に付け替える

Actions の `jingi_thumb_swap`。画像は `jingi-thumb-swap` ブランチの `ready/<uuid>/<枠>.jpg` に先に置く。

- `check` 確かめるだけ（前の画像の保存はする） / `swap` 付け替える（日本時間 5時から10時だけ。本人が「今すぐ」と言った時は `anytime` に印） / `restore` 前の画像に戻す（`uuids` に `all` で全部）
- `hold` 付け替えから外す（`uuid`、または片方だけなら `uuid/1`） / `unhold` 外すのをやめる
- 用意が無い動画は今のサムネのまま。結果は同じブランチの README.md と log.json

朝に1回だけ動かす時は `jingi_thumb_swap_morning` を前の夜に動かしておく。`at` の時刻まで待ってから付け替え、残りが出たら30分後にもう1回だけ動く。やめる時はその実行を Cancel する。くり返しはしない。

## Kickから消えた過去の配信

Actions の `jingi_thumb_old`（`items` に `uuid:投稿の処理のrun id`）。GitHubに90日残る投稿済みの動画 (`seg-*`) から作る。YouTubeには触らない。

- `repack.py` 3日で消えるコメント一式を、`seg-*` の中のコメントから作り直す（絵文字の名前は `emote_names.json` で番号に戻す）
- `unburn.py` 焼き込まれた流れるコメントを、前後のコマの同じ場所を使って消す。顔に消し跡が残るコマは使わない
- 出来た画像は `jingi-thumbs-test` ブランチの `old/<uuid>/`。**1枚ずつ見てから** `ready/` に移して `jingi_thumb_swap` で付ける
- ふだんの投稿 (`process.yml`) は `JT_SEG` が無いので、前と同じ動き

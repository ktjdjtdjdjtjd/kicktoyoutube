# ジンギスカンの新しいサムネの試作

手動でだけ動く `jingi_thumb_trial` から使う。投稿の処理、公開中のサムネ、`state/` には触らない。YouTubeの鍵は使わない。

- `slots.py` 配信の長さから枠を計算し、コメントの山を出す / `prep.py` コメントと文字起こし（料金なし）
- `scene.py` 場面と言葉を選ぶ文と検査 / `frames.py` コマ選び / `cutout.py` 人物の切り抜きと検査
- `look.py` 確定した見た目 / `layout.py` 配置の計算 / `money.py` 料金の記録と上限 / `trial.py` 全体
- 結果は `jingi-thumb-trial-out` ブランチ。途中のコマは暗号にして置く

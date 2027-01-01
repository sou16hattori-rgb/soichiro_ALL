# award-search（原本）

ここが原本。普段起動するのは、claude.aiのアカウントに保存したプラグイン版。プラグイン版は直接編集しない。

## 修正の手順
1. 旧版を `skills/award-search/versions/v<番号>/` に写す
2. `skills/award-search/` を修正し、SKILL.mdの版番号・変更履歴と、`.claude-plugin/plugin.json` の `version` を上げる（v2なら 2.0.0）
3. `python3 skills/award-search/tests/run_tests.py` が全件合格することを確認する
4. コミットしてプッシュする
5. このフォルダを `award-search.plugin`（zip）にまとめ、ファイルのカードから保存し直す

5が済むまで、普段の動作は旧版のまま。

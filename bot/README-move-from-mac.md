# Mac から移す処理（ブランチ move-from-mac）

2026-12-14 時点の写しです。Mac 側の定期処理はまだ動いているので、**切り替える直前にデータ（各 data/）を取り直してください。**

| フォルダ | 中身 | 動かし方 |
|---|---|---|
| bot/game | ゲームの価格と星・ページ生成 | `python bot/game/cloud.py` |
| bot/video | 動画ページ生成・材料の取り込み | `python bot/video/cloud.py` |
| bot/kaden | 家電量販店ボタン | `python bot/kaden/cloud.py` |
| bot/comparison | 比較記事の下書き | `python bot/comparison/cloud.py run gen_articles.py --draft --only <slug>` |
| bot/newrel | 新刊の星の保存 | `python bot/newrel/newrel_rating_save.py …` |

- 環境変数: `RAKUTEN_APP_ID` `RAKUTEN_ACCESS_KEY` `RAKUTEN_AFFILIATE_ID` `YAHOO_APP_ID`
- 追加で必要: `pip install pillow`、`apt-get install fonts-noto-cjk fonts-noto-cjk-extra`（リンク画像の文字）
- ワークフロー（.github/workflows）は作っていません。`cloud.py` は commit / push をしないので、最後に表示される「公開するもの」を add してください。
- 家電の Amazon ボタン（`bot/data/kaden_amazon.json` の確認）は対象外です。`bot/kaden_buttons.py` は main にあるものをそのまま使います。
- ゲームと動画の `gen_hub.py` は Mac の新しい版の写しで、`bot/manga/gen_hub.py` とは中身が違います。

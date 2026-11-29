# autotrader — 株式自動売買フレームワーク（バックテスト / ペーパートレード）

標準ライブラリのみ。実発注は**意図的に未実装**（`LiveBroker` は例外を投げます）。

```bash
python3 -m autotrader                                  # 合成データでデモ
python3 -m autotrader --csv 7203.csv --fast 10 --slow 50
python3 -m unittest discover -s tests
```

CSV: `date,open,high,low,close,volume`

## 構成
- `strategy.py` 売買ロジック（SMAクロス。`Strategy`プロトコルで差し替え可）
- `risk.py` 100株単位、1銘柄上限、損切り、日次損失停止、最大DDキルスイッチ
- `engine.py` 引け後にシグナル→翌寄りで約定（ルックアヘッド無し）
- `broker.py` `PaperBroker`（手数料・スリッページ込み）/ `LiveBroker`（スタブ）

## 実運用前に
1. 実データ（調整後株価）で複数期間・銘柄を検証、過剰最適化に注意
2. 数か月のペーパートレードで約定差・障害対応を確認
3. 証券会社API（kabuステーション等）を `Broker` として実装、少額から
投資は元本割れのリスクがあります。本コードは教育目的で、投資助言ではありません。

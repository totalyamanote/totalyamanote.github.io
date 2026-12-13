#!/usr/bin/env python3
"""新刊カレンダーの星評価（Kindleの商品ページの値）を保存する。
使い方: python bot/newrel/newrel_rating_save.py <ISBN> <星の平均> <件数> <Kindle|Kobo> '<この巻|別の巻（○巻）>'
bot/newrel/data と bot/manga/data の newrel_ratings.json の両方に書く（クラウドの自動生成も同じデータを読む）。
"""
import json, sys
from datetime import date
from pathlib import Path
BOT = Path(__file__).resolve().parent.parent   # リポジトリの bot/
isbn, rating, count, src = sys.argv[1], float(sys.argv[2]), int(sys.argv[3].replace(",", "")), sys.argv[4]
vol = sys.argv[5] if len(sys.argv) > 5 else ""
for f in (BOT / "newrel" / "data" / "newrel_ratings.json", BOT / "manga" / "data" / "newrel_ratings.json"):
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    d[isbn] = {"rating": rating, "count": count, "source": src, "volume_used": vol, "date": date.today().isoformat()}
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print("保存", isbn, rating, count, src, vol)

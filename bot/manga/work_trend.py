# -*- coding: utf-8 -*-
"""「いま検索が伸びている作品」の欄（ゲーム・動画・マンガ共通。2026-12-09 持ち主「トレンドにのっとって」「なぜ今か」）。
data/work_trend.json = {"checked": "YYYY-MM-DD", "game": [{"id","why"}], "video": [...], "manga": [...]}
why は「確かめた出来事（発売・放送・更新）」＋検索の増え方。調べて10日を過ぎたら欄ごと出さない（古い話題を残さない）。"""
import datetime, html, json
from pathlib import Path
_H = Path(__file__).resolve().parent
# 手元は tools/ の1つ上、クラウド（bot/manga を平らに写した場所）は同じ階層の data/
_P = next((d / "data" / "work_trend.json" for d in (_H, _H.parent) if (d / "data" / "work_trend.json").exists()), _H.parent / "data" / "work_trend.json")
CSS = ("<style>.twhy{margin:6px 2px 0;font-size:12.5px;line-height:1.6;overflow-wrap:anywhere}"
       ".twhy b{display:block;color:#c2410c}.tcell{display:flex;flex-direction:column;min-width:0}</style>")


def entries(kind):
    try:
        d = json.loads(_P.read_text(encoding="utf-8"))
        if (datetime.date.today() - datetime.date.fromisoformat(d["checked"])).days > 10:
            return []
        return d.get(kind, [])
    except Exception:  # noqa: BLE001
        return []


def why_html(e):
    return f"<p class=twhy><b>{html.escape(e['head'])}</b>{html.escape(e['why'])}</p>"


def note():
    d = datetime.date.fromisoformat(json.loads(_P.read_text(encoding="utf-8"))["checked"])
    return f"<p class=note style='font-size:12px;margin:0 0 4px'>直近1か月のGoogleの検索の多さと増え方、発売・放送の予定から選んでいます（{d.month}/{d.day}時点。「◯倍」は直近1か月の検索を、その前の1か月と比べた数字）。</p>"

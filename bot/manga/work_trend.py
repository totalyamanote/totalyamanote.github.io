# -*- coding: utf-8 -*-
"""注目の作品の欄（ゲーム・動画・マンガ共通。2026-12-09 持ち主「トレンドにのっとって」「なぜ今か」）。
data/work_trend.json = {"checked": "YYYY-MM-DD", "game": [{"id","why"}], "video": [...], "manga": [...]}
why は確かめた作品の事実だけ（検索の話は書かない）。調べて10日を過ぎたら欄ごと出さない（古い話題を残さない）。"""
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
    """お客さんに見せるのは作品の事実だけ。検索の倍率や選んだ理由は出さない（2026-12-09 持ち主「消費者にとっては関係ない」）。"""
    return f"<p class=twhy>{html.escape(e['why'])}</p>" if e.get("why") else ""


def note():
    return ""

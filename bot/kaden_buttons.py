"""家電の比較記事の各商品に「家電量販店で見る」ボタンを付ける（2026-12-01 坂田さん「家電は、家電量販店と提携できてるところは、そのボタンつけていいよ」）。
元データ：bot/data/kaden_stores.json（手元の tools/kaden_stores.py が型番で調べて作る）。ga.py の仕上げで毎回付け直す（何度実行しても同じ）。
調べた日から7日を過ぎたデータは出さない（在庫が分からないため）。ボタンに値段は書かない。お店のロゴは使わない。"""
import datetime
import html
import json
import re
import unicodedata
from pathlib import Path

BLOCK = re.compile(r"<!--kdn-->.*?<!--/kdn-->", re.S)
CSS = ("<style>.kdn{margin:10px 0 4px}.kdn p{margin:0 0 6px;font-size:13px;font-weight:800}.kdn div{display:flex;flex-wrap:wrap;gap:8px}"
       ".kdn a{display:inline-flex;align-items:baseline;gap:5px;border:2px solid #1d4ed8;border-radius:99px;padding:7px 14px;font-size:14px;font-weight:900;line-height:1.3;text-decoration:none;color:#1d4ed8;background:#fff}"
       ".kdn small{font-size:11px;font-weight:700;color:#555}</style>")


def norm(s):
    return re.sub(r"[\s\-_/・]+", "", unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>]+>", " ", s)))).upper()


def block(p):
    links = "".join(f"<a href='{html.escape(s['url'], quote=True)}' rel='sponsored nofollow noopener' target=_blank "
                    f"aria-label='{html.escape(p['model'])}を{html.escape(s['store'])}（{s['mall']}）で見る'>{html.escape(s['store'])}<small>{s['mall']}</small></a>" for s in p["stores"])
    return f"<!--kdn-->{CSS}<div class=kdn><p>家電量販店で見る（同じ型番）</p><div>{links}</div></div><!--/kdn-->"


def place(t, p):
    """この型番の商品の、購入ボタンのすぐ下に入れる。場所が分からなければ何もしない。"""
    m = norm(p["model"])
    keys = [m] + ([m[:-1]] if m[-1] in "LR" else [])   # 左開き・右開きの記号は、記事の型番に無いことがある
    for bp in re.finditer(r"<!--bp:[\w-]+-->.*?<!--/bp-->", t, re.S):      # 1台ずつの紹介が並ぶ形：その商品の見出しからボタンまでに型番がある
        h3 = t.rfind("<h3", 0, bp.start())
        # 画像の説明（alt）などにも型番があるので、タグを消さずに探す
        seg = re.sub(r"[\s\-_/・]+", "", unicodedata.normalize("NFKC", BLOCK.sub("", t[h3:bp.end()]))).upper() if h3 >= 0 else ""
        if any(k in seg for k in keys):
            return t[:bp.end()] + block(p) + t[bp.end():]
    heads = list(re.finditer(r"<h2 id=item\d+[^>]*>(.*?)</h2>", t, re.S))   # 順位の形
    for k, h in enumerate(heads):
        if not any(k in norm(h.group(1)) for k in keys):
            continue
        end = heads[k + 1].start() if k + 1 < len(heads) else len(t)
        i = t.find("<div class=buybox>", h.end(), end)
        j = t.find("</div>", i) if i >= 0 else -1
        if j >= 0:
            return t[:j + 6] + block(p) + t[j + 6:]
    return t


def apply(root="."):
    root = Path(root)
    f = root / "bot/data/kaden_stores.json"
    if not f.exists():
        return 0
    data = json.loads(f.read_text(encoding="utf-8"))
    limit = (datetime.date.today() - datetime.timedelta(days=7)).isoformat()
    n = 0
    for art, prods in data.items():
        page = root / "articles" / f"{art}.html"
        if not page.exists():
            continue
        t0 = page.read_text(encoding="utf-8")
        t = BLOCK.sub("", t0)
        for p in prods:
            if p.get("stores") and p.get("checked", "") >= limit:
                t = place(t, p)
        if t != t0:
            page.write_text(t, encoding="utf-8")
            n += 1
    return n


if __name__ == "__main__":
    import sys
    print("家電量販店のボタン", apply(sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1])), "ページ")

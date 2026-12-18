"""家電量販店比較（kaden-ryohanten-compare-2026）の一番上に置く「買える家電」の段。
2026-12-18：入口ページなのに買うボタンが36%下にあり、押されていなかった（data/analysis_20261218.md）。
元データ：bot/data/kaden_top.json（商品・楽天/Yahoo!の価格とレビュー）。
使い方: python bot/kaden_top.py [--refresh]
  --refresh … 楽天（商品番号）とYahoo!（同じ店・同じ商品名）の価格・レビュー件数を取り直す。失敗したら前の値のまま。
何度実行しても同じ結果（<!--kdtop-->…<!--/kdtop--> を入れ替える。無ければ <!--/upd--> の直後に入れる）。
毎朝の daily.yml から呼ぶ（ga.py の前）ので、ほかの更新で消えない。"""
import html
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
DATA = BASE / "data" / "kaden_top.json"
PAGE = SITE / "articles" / "kaden-ryohanten-compare-2026.html"
esc = html.escape

CSS = ("<style>.kdt{border:2px solid #bf0000;border-radius:14px;background:var(--card,#fff);padding:10px 12px;margin:12px 0;overflow-wrap:anywhere}"
       ".kdt h2{margin:0 0 2px;font-size:17px;border:0;padding:0}.kdt .sub{margin:0 0 8px;font-size:12px;color:#665d55;border:0!important;padding:0!important;background:none!important}"
       ".kdt ul{list-style:none;margin:0;padding:0;display:grid;gap:10px}.kdt li{display:grid;grid-template-columns:72px 1fr;gap:10px;align-items:start;border-top:1px solid var(--line,#e6dfd5);padding-top:10px}"
       ".kdt li:first-child{border-top:0;padding-top:0}.kdt img{width:72px;height:72px;object-fit:contain;background:#fff;border-radius:8px}"
       ".kdt .t{font-size:13px;line-height:1.45;font-weight:800}.kdt .t small{display:inline-block;margin-right:6px;font-size:10px;font-weight:800;color:#bf0000;border:1px solid #bf0000;border-radius:99px;padding:0 6px}"
       ".kdt .p{margin-top:2px;font-size:12px;color:#444}.kdt .p b{font-size:17px;color:#bf0000}"
       ".kdt .b{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}.kdt .b a{flex:1 1 104px;min-width:0;text-align:center;text-decoration:none;color:#fff!important;font-weight:900;font-size:12.5px;line-height:1.3;border-radius:14px;padding:6px 4px}"
       ".kdt .b a.r{background:#bf0000}.kdt .b a.y{background:#e8590c}.kdt .b a.a{background:#ff9900;color:#111!important}.kdt .b a small{display:block;font-size:11px;font-weight:700;opacity:1;color:#fff!important;margin:0;padding:0;background:none;border:0}.kdt .b a.a small{color:#111!important}"
       ".kdt .pr{margin:8px 0 0;font-size:11px;color:#665d55}</style>")


def jst():
    return datetime.now(timezone(timedelta(hours=9)))


def refresh(d):
    """楽天は商品番号、Yahoo!は同じ店の同じ商品名で、価格とレビュー件数を取り直す（取れなければ前のまま）。"""
    from rakuten import Rakuten, load_config
    from yahoo import Yahoo
    cfg = load_config(BASE) or {}
    api = Rakuten(cfg) if cfg else None
    yh = Yahoo(cfg)
    got = 0
    for it in d["items"]:
        r = it["rakuten"]
        try:
            x = api.item_detail(r["code"]) if api else None
            if x and 0 < x["price"] <= 9800:
                r.update(price=x["price"], reviews=x["review_count"], avg=x["review_avg"])
                got += 1
        except Exception as e:
            print("楽天の取り直し失敗", it["title"], str(e)[:50])
        y = it.get("yahoo")
        if y and yh.ready:
            try:
                for h in yh.search(y["query"], price_to=9800, results=10, sort="-review_count"):
                    if h["shop"] == y["shop"] and h["name"] == y["name"]:
                        y.update(price=h["price"], url=h["url"], reviews=h["review_count"], avg=h["review_avg"])
                        got += 1
                        break
            except Exception as e:
                print("Yahoo!の取り直し失敗", it["title"], str(e)[:50])
    d["checked"] = jst().strftime("%Y-%m-%d")
    return got


def block(d):
    day = datetime.strptime(d["checked"], "%Y-%m-%d")
    rows = ""
    for it in d["items"]:
        r, y = it["rakuten"], it.get("yahoo")
        rv = f"レビュー{r['reviews']:,}件 ★{r['avg']}"
        btn = (f"<a class=r href='{esc(r['url'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(it['title'])}を楽天市場で見る'>"
               f"楽天で見る ›<small>¥{r['price']:,}（税込）</small></a>")
        if y:
            btn += (f"<a class=y href='{esc(y['url'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(it['title'])}をYahoo!ショッピングで見る'>"
                    f"Yahoo!で見る ›<small>¥{y['price']:,}（税込）</small></a>")
        q = urllib.parse.quote(it["title"])
        btn += (f"<a class=a href='https://www.amazon.co.jp/s?k={q}&tag=shogo450e-22' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(it['title'])}をAmazonで探す'>"
                f"Amazonで探す ›<small>検索結果へ</small></a>")
        rows += (f"<li><img src='{esc(r['image'])}' alt='{esc(it['title'])}' width=72 height=72 loading=eager>"
                 f"<div><div class=t><small>{esc(it['tag'])}</small>{esc(it['title'])}</div>"
                 f"<div class=p>楽天 {rv}</div><div class=b>{btn}</div></div></li>")
    return (f"<!--kdtop-->{CSS}<section class=kdt id=kdtop><h2>寒い時期に買う家電（レビューが多い定番・9,800円まで）</h2>"
            f"<p class=sub>【PR】楽天市場のレビュー件数が多い商品から{len(d['items'])}点。価格・レビューは{day.month}/{day.day}時点です。</p>"
            f"<ul>{rows}</ul><p class=pr>この枠の「楽天で見る」「Yahoo!で見る」「Amazonで探す」は広告リンクです（Amazonは商品名の検索結果に移ります）。価格・在庫は変わるので、商品ページで確認してください。店の比較は下の表へ ↓</p></section><!--/kdtop-->")


def put(t, new):
    if "<!--kdtop-->" in t:
        return re.sub(r"<!--kdtop-->.*?<!--/kdtop-->", lambda _: new, t, count=1, flags=re.S)
    if "<!--/upd-->" not in t:
        raise SystemExit("入れる場所（<!--/upd-->）がありません")
    return t.replace("<!--/upd-->", "<!--/upd-->" + new, 1)


def main():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    if "--refresh" in sys.argv:
        try:
            n = refresh(d)
            print("取り直し", n, "件")
            if n:
                DATA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:
            print("取り直しに失敗（前の値のまま）", str(e)[:80])
            d = json.loads(DATA.read_text(encoding="utf-8"))
    t = PAGE.read_text(encoding="utf-8")
    t2 = put(t, block(d))
    if t2 != t:
        PAGE.write_text(t2, encoding="utf-8")
        print("更新：", PAGE.name)


if __name__ == "__main__":
    main()

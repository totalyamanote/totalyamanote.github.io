"""年末の言葉（おせち・クリスマスのギフト・福袋・カレンダー）の「買う枠」を、各ページの一番上に入れる。
2026-12-18：Googleトレンドで年末に伸びている言葉（福袋1.22・ギフト1.26・おせち1.28・カレンダー1.24倍）を売れる形にする（data/analysis_20261218.md）。
元データ：bot/data/yearend_top.json（商品の探し方＝楽天の商品番号・Yahoo!の店名と商品名のキー）。
使い方: python bot/yearend_top.py [--refresh] [ページ名 ...]
  --refresh … 楽天（商品番号で照合）とYahoo!（同じ店・同じ商品名のキーで照合）の価格・レビュー・リンクを取り直す。
              Yahoo!は同じ商品と確認できたものだけボタンを出す。取れなければ前の値のまま。
何度実行しても同じ結果（<!--yetop-->…<!--/yetop--> を入れ替える。無ければ <!--/upd--> の直後に入れる）。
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
DATA = BASE / "data" / "yearend_top.json"
esc = html.escape
MAXP = 9800

CSS = ("<style>.yet{border:2px solid #bf0000;border-radius:14px;background:var(--card,#fff);padding:10px 12px;margin:12px 0;overflow-wrap:anywhere}"
       ".yet h2{margin:0 0 2px;font-size:17px;border:0;padding:0}.yet .sub{margin:0 0 8px;font-size:12px;color:#665d55;border:0!important;padding:0!important;background:none!important}"
       ".yet ul{list-style:none;margin:0;padding:0;display:grid;gap:10px}.yet li{display:grid;grid-template-columns:116px 1fr;gap:10px;align-items:start;border-top:1px solid var(--line,#e6dfd5);padding-top:10px}"
       ".yet li:first-child{border-top:0;padding-top:0}.yet img{width:116px;height:116px;object-fit:contain;background:#fff;border-radius:8px}"
       ".yet .t{font-size:14px;line-height:1.45;font-weight:800}.yet .t small{display:inline-block;margin-right:6px;font-size:10px;font-weight:800;color:#bf0000;border:1px solid #bf0000;border-radius:99px;padding:0 6px}"
       ".yet .p{margin-top:2px;font-size:12px;color:#444}"
       ".yet .b{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}.yet .b a{flex:1 1 104px;min-width:0;text-align:center;text-decoration:none;color:#fff!important;font-weight:900;font-size:12.5px;line-height:1.3;border-radius:14px;padding:6px 4px}"
       ".yet .b a.r{background:#bf0000}.yet .b a.y{background:#e8590c}.yet .b a.a{background:#ff9900;color:#111!important}.yet .b a small{display:block;font-size:11px;font-weight:700;opacity:1;color:#fff!important;margin:0;padding:0;background:none;border:0}.yet .b a.a small{color:#111!important}"
       ".yet li.g{display:block;border-top:0;padding:6px 0 0;font-size:13px;font-weight:900;color:#bf0000}.yet li.g:first-child{padding-top:0}.yet .dl{margin-top:2px;font-size:11.5px;color:#665d55}"
       ".yet .pr{margin:8px 0 0;font-size:11px;color:#665d55}</style>")
EGIFT = re.compile(r"ギフトカード|電子ギフト|ギフト券|eギフト|Amazonギフト|LINEギフト|デジタルギフト|ギフトコード")


def jst():
    return datetime.now(timezone(timedelta(hours=9)))


def _rk(api, it):
    """楽天：商品番号が同じものを探す（番号が無ければ店名で最初の1件）。"""
    spec = it.get("rakuten")
    if not spec or not api:
        return None
    for sort in ("-reviewCount", "standard"):
        try:
            hits = api.search_cheapest(spec["query"], max_price=MAXP, hits=30, sort=sort)
        except Exception as e:
            print("楽天の検索失敗", it["title"], str(e)[:50])
            return None
        for h in hits:
            if (spec.get("code") and h["item_code"] == spec["code"]) or (not spec.get("code") and spec.get("shop") and spec["shop"] in h["shop"]):
                return {"code": h["item_code"], "query": spec["query"], "shop": h["shop"], "url": h["url"], "image": h["image"],
                        "price": h["price"], "reviews": h["review_count"], "avg": h["review_avg"]}
    return None


def _yh(yh, it):
    """Yahoo!：店名とキー（商品名の一部）が両方合うものだけ＝同じ商品と確認できたもの。"""
    spec = it.get("yahoo")
    if not spec or not yh or not yh.ready:
        return None
    try:
        hits = yh.search(spec["query"], price_to=MAXP, results=20, sort="-review_count")
    except Exception as e:
        print("Yahoo!の検索失敗", it["title"], str(e)[:50])
        return None
    for h in hits:
        if spec["shop"] in h["shop"] and spec["key"] in h["name"] and h["price"] <= MAXP:
            return {"query": spec["query"], "shop": spec["shop"], "key": spec["key"], "url": h["url"], "image": h["image"],
                    "price": h["price"], "reviews": h["review_count"], "avg": h["review_avg"]}
    return None


def refresh(d, only=None):
    from rakuten import Rakuten, load_config
    from yahoo import Yahoo
    cfg = load_config(BASE) or load_config(BASE.parent.parent) or {}
    api = Rakuten(cfg) if cfg else None
    yh = Yahoo(cfg)
    got = 0
    for name, pg in d["pages"].items():
        if only and name not in only:
            continue
        for it in pg["items"]:
            r = _rk(api, it)
            if r:
                it["rakuten"] = r
                got += 1
            y = _yh(yh, it)
            if y:
                it["yahoo"] = y
                got += 1
    d["checked"] = jst().strftime("%Y-%m-%d")
    return got


def usable(it):
    r, y = it.get("rakuten"), it.get("yahoo")
    r = r if r and r.get("url") else None
    y = y if y and y.get("url") else None
    return r, y


LINKS = (("osechi", "おせち比較"), ("christmas-cake", "クリスマスケーキ・ギフト"), ("fukubukuro-2027", "福袋2027"))
# calendar-2027 は目立たせない（2026-12-18 坂田さん「カレンダーいらね」）。リンクもしない・更新もしない（ページは残す）


def block(pg, checked, me=""):
    day = datetime.strptime(checked, "%Y-%m-%d")
    rows, n, grp = "", 0, None
    items = [it for it in pg["items"] if not EGIFT.search(it["title"] + it["tag"])]   # 電子ギフト・ギフトカードは載せない
    order = list(dict.fromkeys(it.get("group", "") for it in items))
    def _rv(it):
        r_, y_ = usable(it)
        return -max((x["reviews"] or 0) for x in (r_, y_) if x) if (r_ or y_) else 0
    items = sorted(items, key=lambda it: (order.index(it.get("group", "")), _rv(it)))   # 区分ごとにレビューが多い順
    for it in items:
        r, y = usable(it)
        if not (r or y):
            continue
        if it.get("group") and it["group"] != grp:
            grp = it["group"]
            rows += f"<li class=g>{esc(grp)}</li>"
        main = r or y
        n += 1
        rv = "　".join(f"{lab} レビュー{x['reviews']:,}件 ★{x['avg']}" for lab, x in (("楽天", r), ("Yahoo!", y)) if x and x["reviews"])
        btn = ""
        if r:
            btn += (f"<a class=r href='{esc(r['url'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(it['title'])}を楽天市場で見る'>"
                    f"楽天で見る ›<small>¥{r['price']:,}（税込）</small></a>")
        if y:
            btn += (f"<a class=y href='{esc(y['url'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(it['title'])}をYahoo!ショッピングで見る'>"
                    f"Yahoo!で見る ›<small>¥{y['price']:,}（税込）</small></a>")
        q = urllib.parse.quote(re.sub(r"[（(].*?[）)]", "", it["title"]).strip())
        btn += (f"<a class=a href='https://www.amazon.co.jp/s?k={q}&tag={esc(pg.get('amazon_tag', 'shogo450e-22'))}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(it['title'])}をAmazonで探す'>"
                f"Amazonで探す ›<small>検索結果へ</small></a>")
        rows += (f"<li><img src='{esc(main['image'])}' alt='{esc(it['title'])}' width=116 height=116 loading=eager>"
                 f"<div><div class=t><small>{esc(it['tag'])}</small>{esc(it['title'])}</div>"
                 f"<div class=p>{rv}</div>" + (f"<div class=dl>お届け：{esc(it['deliver'])}</div>" if it.get("deliver") else "") + f"<div class=b>{btn}</div></div></li>")
    if not n:
        return ""
    rel = "<p class=pr>年末の買い物：" + "　".join(f"<a href='{a}.html'>{esc(n)}</a>" for a, n in LINKS if a != me) + "</p>"
    return (f"<!--yetop-->{CSS}<section class=yet id=yetop><h2>{esc(pg['h2'])}</h2>"
            f"<p class=sub>【PR】楽天市場・Yahoo!ショッピングで買える{n}点（区分ごとにレビュー件数が多い順）。価格・レビューは{day.month}/{day.day}時点です。{esc(pg['sub_tail'])}</p>"
            f"<ul>{rows}</ul><p class=pr>この枠の「楽天で見る」「Yahoo!で見る」「Amazonで探す」は広告リンクです（Amazonは商品名の検索結果に移ります）。価格・在庫は変わります。</p>{rel}</section><!--/yetop-->")


def put(t, new):
    if "<!--yetop-->" in t:
        return re.sub(r"<!--yetop-->.*?<!--/yetop-->", lambda _: new, t, count=1, flags=re.S)
    if "<!--/upd-->" in t:
        return t.replace("<!--/upd-->", "<!--/upd-->" + new, 1)
    m = re.search(r"</h1>", t)
    if not m:
        raise SystemExit("入れる場所がありません")
    return t[:m.end()] + new + t[m.end():]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    d = json.loads(DATA.read_text(encoding="utf-8"))
    if "--refresh" in sys.argv:
        try:
            n = refresh(d, args or None)
            print("取り直し", n, "件")
            if n:
                DATA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:
            print("取り直しに失敗（前の値のまま）", str(e)[:80])
            d = json.loads(DATA.read_text(encoding="utf-8"))
    if not d.get("checked"):
        raise SystemExit("data/yearend_top.json に値がありません（--refresh を先に）")
    for name, pg in d["pages"].items():
        if args and name not in args:
            continue
        page = SITE / pg["file"]
        if not page.exists():
            continue   # 新しいページは gen_yearend.py（親フォルダ）が先に作る
        new = block(pg, d["checked"], name)
        if not new:
            continue
        t = page.read_text(encoding="utf-8")
        t2 = put(t, new)
        if t2 != t:
            page.write_text(t2, encoding="utf-8")
            print("更新：", page.name)


if __name__ == "__main__":
    main()

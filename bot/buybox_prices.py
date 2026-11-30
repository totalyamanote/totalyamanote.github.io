"""比較記事の「この商品を買えるストア」ボタンの値段を毎朝取り直す（2026-12-01：作ったときの値段のまま残っていたため）。
楽天は商品番号で、Yahoo!はストアと商品コードが同じものを探して書き換え、「おトク」の印も付け直す。
売り切れ・見つからないボタンは値段を消す（古い値段を残さない）。APIの失敗は前のまま。
Yahoo!から選んだ商品の欄は run_daily.py の update_articles が、アウトドア比較は outdoor_prices.py が更新するので触らない。run_daily.py から呼ぶ。"""
import html
import re
import urllib.parse
from pathlib import Path

from rakuten import SEARCH_URL

SKIP = {"outdoor-brands-2026.html"}
BOX = re.compile(r"<div class=buybox>.*?</div>", re.S)
ANCHOR = re.compile(r"<a class=([ry]) href='([^']*)'[^>]*>.*?</a>", re.S)
SMALLS = re.compile(r"(?:<small[^>]*>(?:(?!</small>).)*</small>)+(?=</a>)", re.S)
NO_PRICE = "<small class=pt>価格はストアで確認</small>"


def rakuten_price(api, url):
    """(値段, 実質で引くポイント, ボタンの文字)。売り切れは None。対象の形でなければ KeyError。"""
    u = urllib.parse.unquote(html.unescape(url))
    m = re.search(r"item\.rakuten\.co\.jp/([^/]+)/.*?m\.rakuten\.co\.jp/[^/]+/i/(\d+)", u)
    if not m:
        raise KeyError("楽天の商品番号なし")
    items = api._get(SEARCH_URL, {"itemCode": f"{m[1]}:{m[2]}", "hits": 1}).get("Items", [])
    if not items:
        return None
    price, rate = int(items[0]["itemPrice"]), int(items[0].get("pointRate") or 1)
    pt = price * rate // 100
    return price, pt, f"<small>¥{price:,}〜</small><small class=pt>ポイント{rate}倍（+{pt:,}pt）</small>"


def yahoo_price(yh, url, name):
    u = urllib.parse.unquote(html.unescape(url))
    m = re.search(r"store\.shopping\.yahoo\.co\.jp/([^/]+)/([^/?&]+)\.html", u)
    if not m:
        raise KeyError("Yahoo!の商品コードなし")
    for q in [m[2]] + ([name[:30]] if name else []):
        for h in yh.search(q, results=30, seller_id=m[1]):
            if h["item_code"] != f"yahoo:{m[1]}_{m[2]}":
                continue
            price, base, ly = h["price"], h["pt_base"], h["pt_ly"]
            pct = lambda p: round(p * 100 / price)
            if base and ly:
                text = f"ポイント{pct(base)}%（+{base:,}pt）＋連携で+{ly:,}pt"
            elif ly:
                text = f"+{ly:,}pt（{pct(ly)}%・連携時）"
            elif base:
                text = f"ポイント{pct(base)}%（+{base:,}pt）"
            else:
                text = "ポイントはストアで確認"
            return price, base + ly, f"<small>¥{price:,}〜</small><small class=pt>{text}</small>"
    return None


def update(site, api, yh):
    changed = failed = gone = 0
    for f in sorted((Path(site) / "articles").glob("*.html")):
        if f.name in SKIP:
            continue
        t = f.read_text(encoding="utf-8")
        parts = re.split(r"(?=<h2[ >])", t)
        for i, blk in enumerate(parts):
            if "<div class=buybox>" not in blk or "Yahoo!・レビュー" in blk:
                continue
            al = re.search(r"<!--price-->.*?alt='([^']*)'", blk, re.S) or re.search(r"alt='([^']*)の商品画像'", blk)
            name = html.unescape(al[1]) if al else ""

            def box(bm):
                nonlocal failed, gone
                eff = {}

                def anchor(am):
                    nonlocal failed, gone
                    kind, whole = am[1], am[0]
                    if not SMALLS.search(whole):
                        return whole
                    try:
                        got = rakuten_price(api, am[2]) if kind == "r" else (yahoo_price(yh, am[2], name) if yh and yh.ready else KeyError)
                    except Exception as e:  # noqa: BLE001  APIの失敗などは前のまま
                        failed += 1
                        print("  ボタンの値段を取れず", f.name, kind, str(e)[:60])
                        return whole
                    if got is KeyError:
                        return whole
                    if got is None:
                        gone += 1
                        return SMALLS.sub(NO_PRICE, whole)
                    eff[kind] = got[0] - got[1]
                    return SMALLS.sub(lambda _: got[2], whole)

                new = ANCHOR.sub(anchor, bm[0])
                if len(eff) == 2 or (len(re.findall(r"<a class=[ry] ", new)) == 2 and NO_PRICE in new):
                    new = new.replace("<em>おトク</em>", "")
                    if len(eff) == 2 and eff["r"] != eff["y"]:
                        low = min(eff, key=eff.get)
                        new = re.sub(rf"(<a class={low} [^>]*><span class=sn>(?:(?!</span>).)*)</span>", r"\1<em>おトク</em></span>", new, count=1, flags=re.S)
                return new

            parts[i] = BOX.sub(box, blk)
        u = "".join(parts)
        if u != t:
            f.write_text(u, encoding="utf-8")
            changed += 1
    print(f"ストアボタンの値段：書き換えた記事{changed} / 値段を消したボタン{gone} / 取れなかったボタン{failed}")
    return changed

"""ゲームの掲載ソフトの価格を今日の値に取り直す（2026-11-28 持ち主「サイト更新 日付も最新に 毎日 変更しといて」）。
取れたソフトだけ checked を今日にする。取れなかったソフトは前の価格と前の日付のまま（古い価格に今日の日付を付けない）。
使い方：python3 tools/game_refresh.py（このあと game_prices.py → review_sum.py → gen_game.py）"""
import datetime, json, re, sys, time, urllib.parse
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from rakuten import Rakuten, load_config, SEARCH_URL  # noqa: E402

BOOKS = "https://openapi.rakuten.co.jp/services/api/BooksGame/Search/20170404"
NG = re.compile(r"中古|セット|まとめ|amiibo|攻略|ガイドブック|フィギュア|訳アリ|訳あり|傷あり|開封|ジャンク")
P = HERE / "data" / "game_selected.json"


def dest(u):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
    return (q.get("pc") or [u])[0]


def ichiba_new(R, jan):
    """同じJANの新品を、大手の楽天市場店から安い順に1つ。"""
    rows = [x.get("Item", x) for x in R._get(SEARCH_URL, {"keyword": jan, "hits": 30, "sort": "+itemPrice", "availability": 1}).get("Items", [])]
    return next((x for x in rows if not NG.search(x.get("itemName", "")) and re.search(r"Joshin|ジョーシン|ビック|ヤマダ|ノジマ|エディオン|コジマ|ソフマップ", x.get("shopName", ""))), None)


def main():
    R = Rakuten(load_config(HERE))
    sel = json.loads(P.read_text(encoding="utf-8"))
    today = datetime.date.today().isoformat()
    ok, ng = 0, []
    for g in sel:
        try:
            if g.get("rlabel") == "楽天市場":   # 楽天ブックスに無いソフト：いま使っている同じ店の同じJANだけ
                shop = urllib.parse.urlsplit(dest(g["url"])).path.strip("/").split("/")[0]
                rows = [x.get("Item", x) for x in R._get(SEARCH_URL, {"keyword": g["jan"], "hits": 30}).get("Items", [])]
                hit = next((x for x in rows if not NG.search(x.get("itemName", "")) and f"/{shop}/" in x.get("itemUrl", "")), None)
            else:
                rows = [x.get("Item", x) for x in R._get(BOOKS, {"jan": g["jan"], "booksGenreId": "006", "outOfStockFlag": 1}).get("Items", [])]
                hit = next((x for x in rows if x.get("jan") == g["jan"]), None)
            if hit and g.get("rlabel") != "楽天市場" and not hit.get("availability"):   # 楽天ブックスで注文できなくなったら、大手の楽天市場店の新品に入れ替える（2026-11-29）
                hit = ichiba_new(R, g["jan"])
                if hit:
                    g["rlabel"] = "楽天市場"
                    print("楽天ブックスで注文できないので入れ替え", g["title"][:24], hit.get("shopName"))
            price = int((hit or {}).get("itemPrice") or 0)
            if hit and price >= 1000 and 0.5 <= price / g["price"] <= 1.6:   # 大きく違う値は取り違えのおそれがあるので使わない
                if price != g["price"]:
                    print("価格が変わった", g["title"][:24], g["price"], "→", price)
                g["price"] = price
                g["url"] = hit.get("affiliateUrl") or g["url"]
                g["checked"] = today
                ok += 1
            else:
                ng.append((g["title"][:24], price))
        except Exception as e:
            ng.append((g["title"][:24], str(e)[:50]))
        time.sleep(1.1)
    P.write_text(json.dumps(sel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"ゲームの価格 {ok}/{len(sel)} 本を今日の値にした")
    for t, why in ng:
        print("  前の値のまま", t, why)
    return 0 if ok >= len(sel) * 0.7 else 1


if __name__ == "__main__":
    sys.exit(main())

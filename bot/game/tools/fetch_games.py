"""楽天ブックス ゲーム検索API から、PS5・Switch 2・Switch の売れ筋ソフト（パッケージ版）を data/game_works.json に保存する。
事実だけ（題名・機種・発売元・発売日・価格・レビュー平均と件数・画像・アフィリエイトURL）。説明文は楽天の商品説明のまま載せない（別ファイルで自分の言葉にする）。"""
import json, re, sys, datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import rakuten

URL = "https://openapi.rakuten.co.jp/services/api/BooksGame/Search/20170404"
HW = {"PS5": "ps5", "Nintendo Switch 2": "switch2", "Nintendo Switch": "switch"}
NG = re.compile(r"特典|セット|本体|同梱|限定版|コントローラー|ケース|カード|ゲーム機|amiibo|アミーボ|ダウンロード|DL版|パスポート|ギフト|プリペイド|ポイント|<|セレクション.*ベスト")

def norm(t):
    t = re.sub(r"[【\[（(].*?[】\]）)]", "", t)
    t = re.sub(r"\s|　|-|ー|-", "", t)
    return t.lower()


def overall_rank(r, pages=12):
    """ハード関係なく、楽天ブックスのゲーム全体の売れ筋順（sort=sales）。JAN→順位（1が最も売れている）。"""
    rank, n = {}, 0
    for page in range(1, pages + 1):
        d = r._get(URL, {"booksGenreId": "006", "sort": "sales", "hits": 30, "page": page})
        for it in d.get("Items", []):
            it = it.get("Item", it)
            n += 1
            if it.get("jan") and it["jan"] not in rank:
                rank[it["jan"]] = n
    return rank


def main():
    cfg = rakuten.load_config(HERE)
    r = rakuten.Rakuten(cfg)
    out, seen = {}, set()
    RK = overall_rank(r)
    today = datetime.date.today().isoformat()
    for hw, key in HW.items():
        got = []
        for kw in ("", ):
            for page in (1, 2, 3, 4, 5):
                d = r._get(URL, {"booksGenreId": "006", "hardware": hw, "sort": "sales", "hits": 30, "page": page})
                for it in d.get("Items", []):
                    it = it.get("Item", it)
                    t = it.get("title", "")
                    if it.get("hardware") != hw or NG.search(t):
                        continue
                    price = int(it.get("itemPrice") or 0)
                    if not (1500 <= price <= 9800):
                        continue
                    n = norm(t)
                    if n in seen:
                        continue
                    seen.add(n)
                    got.append({
                        "title": re.sub(r"\s+", " ", t).strip(), "hw": key, "hw_name": {"PS5": "PlayStation 5"}.get(hw, hw), "label": it.get("label", ""),
                        "sales_date": it.get("salesDate", ""), "price": price,
                        "rating": float(it.get("reviewAverage") or 0), "reviews": int(it.get("reviewCount") or 0),
                        "jan": it.get("jan", ""), "caption": (it.get("itemCaption") or "")[:600],
                        "url": it.get("affiliateUrl") or it.get("itemUrl", ""),
                        "image": it.get("largeImageUrl") or it.get("mediumImageUrl", ""),
                        "checked": today, "sales_rank": RK.get(it.get("jan", ""), 9999),
                    })
        out[key] = got
        print(hw, len(got))
    (HERE / "data" / "game_works.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

main()

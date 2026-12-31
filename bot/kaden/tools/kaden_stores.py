"""家電の比較記事の商品が、家電量販店（楽天市場店・Yahoo!店）に出ているかを調べる（2026-12-01 持ち主「家電は、家電量販店と提携できてるところは、そのボタンつけていいよ」）。
使い方：/usr/bin/python3 tools/kaden_stores.py      → site/bot/data/kaden_stores.json を作り直す（ページへの反映は bot/kaden_buttons.py が ga.py の仕上げで行う）
決まり：型番が商品名に入っている・在庫あり・中古や部品ではない・報酬の料率が0より大きい（アフィリエイトがつく）ものだけ。1つのお店につき1つ（楽天市場店を先に、無ければYahoo!店）。
価格・送料の有無もAPIの値を残し、ボタンに出す（2026-12-01 持ち主「アフィリエイトつくのだけ、ね　家電量販店のボタンにも価格見えるようにしといて」）。
ヤマダモール（ymall.jp）は、家電の検索結果が提携の対象外の公式通販（yamada-denkiweb.com）へ進むので使わない。ヤマダは楽天市場店・Yahoo!店へ。"""
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path

H = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(H))
from rakuten import SEARCH_URL, Rakuten, load_config  # noqa: E402
from yahoo import Yahoo  # noqa: E402

OUT = H / "site/bot/data/kaden_stores.json"
# 記事 → [(型番, 検索の言葉)]。記事に家電の商品を足したら、ここにも型番を足す
PRODUCTS = {
    "kotatsu": ["PKC-70S", "EKA-680AW"],
    "tv-makers": ["K-55XR70M2", "TV-55Z95C", "55Z870N", "4T-C55FN2", "55U9S"],
    "drum-washer": ["NA-LX127FL", "BD-SG110KL", "TW-127XP5L", "AQW-DMS10A", "FLK842"],
    "humidifier": ["FE-KX07D", "KKS1-B25E"],
    "electric-shaver": ["ES-RT2N-K", "300s-B", "S1133/41", "RMH-F470B", "IZF-V553W"],
    "hair-dryer": ["EH-NA0K", "IB-RP7"],
    # 違い型の記事の「買うならこの数点」（bot/cta_box.py の vs_picks。tools/kaden_stores.py と同じ内容に揃えた。2026-12-31：クラウドの写しに無く、12/23から3記事のブロックが消えていた）
    "vs_oled-vs-lcd": ["K-55XR80M2", "TV-55Z95C", "K-55XR70M2"],
    "vs_drum-vs-tategata": ["NA-LX127FL", "NA-FA10K6", "BW-V100P"],
    "vs_ih-vs-micom-rice-cooker": ["SR-N210E", "SR-A110D", "NL-DT10"],
}
# お店（表示の名前, 楽天の店コード, Yahoo!の店コード）
CHAINS = [("ビックカメラ", "biccamera", None), ("ヤマダ", "yamada-denki", "yamada-denki"), ("コジマ", "r-kojima", "y-kojima"),
          ("ジョーシン", "jism", "joshin"), ("エディオン", "edion", None), ("ケーズデンキ", "ksdenki", "ksdenki"), ("ソフマップ", None, "y-sofmap")]
NG = re.compile(r"リファービッシュ|整備済|再生品|再調整|並行輸入|中古|展示品|アウトレット|訳あり|リユース|レンタル|延長保証のみ|保証単品|替刃|替え刃|フィルター|カートリッジ|専用スタンド|壁掛け|金具|ケーブル|リモコン|保護(?:パネル|フィルム|カバー)|交換用|部品")


def norm(s):
    return re.sub(r"[\s\-_/・]+", "", unicodedata.normalize("NFKC", s)).upper()


def match(name, model):
    return norm(model) in norm(name) and not NG.search(name)


def rakuten_hit(r, shop, model):
    try:
        d = r._get(SEARCH_URL, {"shopCode": shop, "keyword": model, "hits": 10, "formatVersion": 2, "availability": 1})
    except Exception as e:  # 通信の失敗は「無し」にしない（呼び出し元で前の結果を残す）
        raise RuntimeError(f"楽天 {shop} {model}: {str(e)[:80]}")
    hits = [x for x in d.get("Items") or [] if match(x.get("itemName", ""), model) and x.get("affiliateUrl") and float(x.get("affiliateRate") or 0) > 0]
    return min(hits, key=lambda x: x["itemPrice"]) if hits else None


def yahoo_hit(y, shop, model):
    hits = [x for x in y.search(model, results=10, seller_id=shop) if match(x["name"], model) and x["price"] and float(x["aff_rate"]) > 0 and x["condition"] != "used"]
    return min(hits, key=lambda x: x["price"]) if hits else None


def main():
    cfg = load_config(H)
    r, y = Rakuten(cfg), Yahoo(cfg)
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    out, fail = {}, 0
    for art, models in PRODUCTS.items():
        out[art] = []
        for model in models:
            found = []
            try:
                for name, rs, ys in CHAINS:
                    h = rakuten_hit(r, rs, model) if rs else None
                    if h:
                        found.append({"store": name, "mall": "楽天", "url": h["affiliateUrl"], "price": h["itemPrice"], "title": h["itemName"][:80], "rate": h["affiliateRate"],
                                      "from": (h.get("itemPriceMax3") or 0) > h["itemPrice"],   # 色などで値段が分かれる商品は「〜」
                                      # postageFlag=1でも、3,980円以上は多くの店が「送料無料ライン」で無料（2026-12-01に商品ページで確認）。
                                      "postage": "送料別" if h.get("postageFlag") == 1 and h["itemPrice"] < 3980 else ""})
                        continue
                    h = yahoo_hit(y, ys, model) if ys else None
                    if h:
                        found.append({"store": name, "mall": "Yahoo!", "url": h["url"], "price": h["price"], "title": h["name"][:80], "rate": h["aff_rate"],
                                      "postage": {2: "", 3: "送料条件あり"}.get(h["ship_code"], "送料は店で確認")})
            except Exception as e:
                fail += 1
                print("取れない：", e)
                prev = next((x for x in old.get(art, []) if x["model"] == model), None)
                if prev:
                    out[art].append(prev)
                continue
            if found:   # 値段がほかより大きく安いものは、別の物（付属品など）の可能性があるので外す
                mid = sorted(f["price"] for f in found)[len(found) // 2]
                found = [f for f in found if f["price"] >= mid * 0.6]
            out[art].append({"model": model, "checked": datetime.date.today().isoformat(), "stores": found})
            print(art, model, "→", "・".join(f"{f['store']}({f['mall']}) {f['price']:,}" for f in found) or "なし")
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("書き出し", OUT.name, "失敗", fail)


if __name__ == "__main__":
    main()

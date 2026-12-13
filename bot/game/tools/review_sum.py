"""ゲームの星と件数＝楽天市場（全店）とYahoo!ショッピング（全店）の合計（2026-11-26 持ち主。Amazonの星は規約で使えないため）。
JANで同じ商品を探し、中古・セット品は除いて、件数を足し、星は件数で重みをつけた平均にする。結果：data/game_reviewsum.json
使い方：python3 tools/review_sum.py"""
import datetime, json, re, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from rakuten import Rakuten, SEARCH_URL  # noqa: E402
from yahoo import Yahoo  # noqa: E402

NG = re.compile(r"中古|セット|まとめ|amiibo|攻略|ガイドブック|フィギュア")
cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
R, Y = Rakuten(cfg), Yahoo(cfg)
out_p = HERE / "data" / "game_reviewsum.json"
out = json.loads(out_p.read_text(encoding="utf-8")) if out_p.exists() else {}
for g in json.loads((HERE / "data" / "game_selected.json").read_text(encoding="utf-8")):
    jan, slug = g["jan"], g["slug"]
    try:
        rk = []
        for page in (1, 2, 3):
            its = [x.get("Item", x) for x in R._get(SEARCH_URL, {"keyword": jan, "hits": 30, "page": page}).get("Items", [])]
            rk += its
            if len(its) < 30:
                break
        rk = [(int(x.get("reviewCount") or 0), float(x.get("reviewAverage") or 0)) for x in rk if not NG.search(x.get("itemName", ""))]
        time.sleep(1.2)
        yh = [(int(h.get("review_count") or 0), float(h.get("review_avg") or 0)) for h in Y.search_jan(jan, results=50) if not NG.search(h.get("name", ""))]
    except Exception as e:  # 取れなかったときは前の値のまま
        print("取得できず", slug, str(e)[:60])
        continue
    rk, yh = [(c, a) for c, a in rk if a > 0], [(c, a) for c, a in yh if a > 0]   # 星が0で返る件数は数えない
    rn, yn = sum(n for n, _ in rk), sum(n for n, _ in yh)
    n = rn + yn
    avg = round(sum(c * a for c, a in rk + yh) / n, 2) if n else 0
    out[slug] = {"count": n, "rating": avg, "rakuten": rn, "yahoo": yn, "checked": datetime.date.today().isoformat()}
    print(g["title"][:24], "楽天", rn, "+ Yahoo", yn, "=", n, avg)
out_p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

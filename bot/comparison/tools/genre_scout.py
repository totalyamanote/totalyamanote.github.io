"""比較記事のジャンル選び：「2モール以上で同じ商品（JAN一致）」があり、人気（レビュー数）が高く、1件あたりの報酬が大きいジャンルを探す。
結果は data/genre_scout.json（スコア順）。スコア＝2モール商品の人気（楽天+Yahoo!レビュー数）× 中央値価格（＝1件の報酬の大きさ）。"""
import json, statistics, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from yahoo import Yahoo
from rakuten import Rakuten
from gen_articles import SEARCH_URL, NG_ACC, TOPICS

CANDS = sys.argv[1:] or ["加湿器 卓上", "加湿器 超音波", "ヘアドライヤー 大風量", "ヘアアイロン ストレート", "電動歯ブラシ", "ワイヤレスイヤホン",
    "モバイルバッテリー", "電気ケトル", "ホットアイマスク 充電", "湯たんぽ 充電式", "ネックウォーマー 電熱", "毛玉取り機", "体組成計",
    "マッサージガン", "美顔器", "スマートウォッチ", "セラミックヒーター 小型", "電気ひざ掛け", "ホットカーペット 1畳", "フットヒーター",
    "電動鼻毛カッター", "ボディトリマー", "LEDデスクライト", "サーキュレーター", "布団乾燥機", "電気圧力鍋", "ハンドブレンダー",
    "コーヒーメーカー", "ネックマッサージャー", "ロボット掃除機", "ハンディクリーナー", "スティック掃除機", "ヘアバーム", "日焼け止め"]
cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
Y, R = Yahoo(cfg), Rakuten(cfg)
done = {t[0] for t in TOPICS}
out = []
for kw in CANDS:
    try:
        hits = Y.search(kw, results=50, sort="-review_count")
    except Exception as e:
        print(kw, "Yahoo失敗", e); time.sleep(5); continue
    head = kw.split()[0]
    cand = [h for h in hits if h["jan"].startswith(("45", "49")) and 1000 <= h["price"] <= 9800 and h["review_count"] >= 30
            and head in h["name"] and not NG_ACC.search(h["name"])]
    seen, two = set(), []
    for h in sorted(cand, key=lambda x: -x["review_count"])[:10]:
        if h["jan"] in seen: continue
        seen.add(h["jan"])
        try:
            r = R._get(SEARCH_URL, {"keyword": h["jan"], "hits": 10, "sort": "-reviewCount", "availability": 1}).get("Items", [])
        except Exception:
            time.sleep(2); continue
        time.sleep(1.1)
        r = [x for x in r if int(x.get("reviewCount") or 0) >= 50 and float(x.get("reviewAverage") or 0) >= 4.0 and int(x["itemPrice"]) <= 9800]
        if r:
            two.append({"jan": h["jan"], "name": h["name"][:40], "price": h["price"], "yrv": h["review_count"], "rrv": int(r[0]["reviewCount"])})
    pop = sum(x["yrv"] + x["rrv"] for x in two)
    med = int(statistics.median([x["price"] for x in two])) if two else 0
    score = pop * med // 1000 if len(two) >= 3 else 0
    out.append({"kw": kw, "two_mall": len(two), "popularity": pop, "median_price": med, "score": score, "items": two})
    print(f"{kw:<16} 2モール{len(two)} 人気{pop:>6} 中央値¥{med:>5,} スコア{score:>7,}", flush=True)
out.sort(key=lambda x: -x["score"])
(HERE / "data" / "genre_scout.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n上位:", [(x["kw"], x["score"]) for x in out[:10]])

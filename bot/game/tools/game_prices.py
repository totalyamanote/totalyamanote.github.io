# -*- coding: utf-8 -*-
"""ゲームページのYahoo!ショッピングの価格（新品・在庫あり・安い順の最安）を、JANコードで取る。data/game_yahoo.json に保存。
Yahoo!ショッピングのAPI（公式）で取る。Amazonの価格はAmazonの規約で（PA-API以外では）載せられない／ゲオは取得APIがないため載せない。"""
import json, sys, time, urllib.parse, urllib.request, datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import yahoo as Y
import stock_check as SC   # 商品ページの在庫（APIは在庫ありでも、ページは全部売り切れのことがある・2026-11-29）

API = Y.API
cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
y = Y.Yahoo(cfg)
if not y.ready:
    sys.exit("Yahoo API の設定がありません")
vc = f"https://ck.jp.ap.valuecommerce.com/servlet/referral?sid={y.sid}&pid={y.pid}&vc_url="
sel = json.loads((HERE / "data" / "game_selected.json").read_text(encoding="utf-8"))
try:   # 取れなかったソフトは前の値を残す（429で消えないように。2026-11-27）
    prev = json.loads((HERE / "data" / "game_yahoo.json").read_text(encoding="utf-8"))
except Exception:
    prev = {}
out = {}
for x in sel:
    jan = x["jan"]
    q = {"appid": y.appid, "jan_code": jan, "results": 20, "sort": "+price", "in_stock": "true", "condition": "new",
         "affiliate_type": "vc", "affiliate_id": vc}
    data = None
    for t in range(4):
        try:
            req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "yamanote/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            break
        except Exception as e:
            err = str(e)[:60]
            time.sleep(5 + t * 8)
    if data is None:
        print("ERR", x["title"][:20], err)
        if jan in prev:
            out[jan] = prev[jan]
        continue
    best = None
    for h in data.get("hits", []):
        if not str(h.get("url", "")).startswith("https://ck.jp.ap.valuecommerce.com/"):
            continue
        price = int(h.get("price") or 0)
        # 本体・周辺機器・セット品・特典付きが混ざらないよう、JAN一致の新品だけ（APIがJANで絞る）。極端に安い（定価の半分未満）ものは除く。
        nm = h.get("name", "")
        if any(w in nm for w in ("訳アリ", "訳あり", "箱傷", "傷あり", "中古", "ジャンク", "開封", "アウトレット")):
            continue
        if price < int(x["price"] * 0.5):
            continue
        if SC.state(SC.dest_of(h["url"]) or h["url"])[0] in ("売り切れ", "なくなった"):
            continue
        best = {"price": price, "url": h["url"], "shop": (h.get("seller") or {}).get("name", ""), "name": h.get("name", "")[:60]}
        break
    if best:
        out[jan] = {**best, "date": datetime.date.today().isoformat()}
    time.sleep(1.0)
(HERE / "data" / "game_yahoo.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("Yahoo価格", len(out), "/", len(sel))

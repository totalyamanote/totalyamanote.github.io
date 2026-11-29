"""超PayPay祭の記事（articles/yahoo-paypay-202612.html）の商品の段を、更新のたびに入れ替える（2026-11-29）。
Yahoo!ショッピングで、レビュー300件以上・★4.3以上の商品を分野ごとに1つずつ選び、ポイントの多い順に12点。
価格・ポイント・レビューは取得した時点の値。bot/basket_prices.py の最後に呼ぶ（YAHOO_APP_ID がある段）。"""
import html, os, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from rakuten import load_config   # noqa: E402
from yahoo import Yahoo           # noqa: E402
from run_daily import short_name  # noqa: E402

SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
ART = SITE / "articles" / "yahoo-paypay-202612.html"
KEYS = ["電気毛布", "加湿器", "ドライヤー", "ワイヤレスイヤホン", "ダウンジャケット", "スニーカー", "電気シェーバー", "掃除機",
        "プロテイン", "化粧水", "炭酸水 48本", "着る毛布", "圧力鍋", "電動歯ブラシ", "セラミックヒーター", "マットレス"]
NG = re.compile(r"中古|訳あり|ジャンク|交換用|替えブラシ|フィルターのみ|ふるさと納税")
N = 12
esc = html.escape


def collect(yh):
    out, seen = [], set()
    for kw in KEYS:
        try:
            hits = yh.search(kw, price_from=1980, results=20)
        except Exception as e:  # noqa: BLE001
            print("Yahoo!の取得に失敗", kw, str(e)[:60]); continue
        ok = [h for h in hits if h["review_count"] >= 300 and h["review_avg"] >= 4.3 and h["image"] and not NG.search(h["name"]) and h["item_code"] not in seen]
        if not ok:
            continue
        best = max(ok, key=lambda h: (h["point"] * 100 // max(h["price"], 1), h["review_count"]))
        seen.add(best["item_code"]); out.append(best)
    out.sort(key=lambda h: (-(h["point"] / max(h["price"], 1)), -h["review_count"]))
    return out[:N]


def render(items, day):
    cards = ""
    for it in items:
        nm = short_name(re.sub(r"≪[^≫]*≫|《[^》]*》|「[^」]*(?:OFF|円|倍|位|まで)[^」]*」", " ", it["name"]), 40)
        nm = re.sub(r"^[!！?？、。・/／|｜:：\s]+", "", nm)
        cards += (f"<a class=item href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank style='text-decoration:none'>"
                  f"<img src='{esc(it['image'])}' alt='{esc(nm)}' loading=lazy><div class=in><b>{esc(nm)}</b>"
                  f"<span class=eff>実質¥{it['effective']:,}〜</span>"
                  f"<span class=calc>価格¥{it['price']:,}〜 − {it['point']:,}pt（{day}時点。LINEヤフーのアカウント連携分を含む場合があります）</span>"
                  f"<span class=rv>Yahoo!レビュー{it['review_count']:,}件 ★{it['review_avg']}</span></div></a>")
    return f"<!--ypg--><div class=grid>{cards}</div><!--/ypg-->"


def apply(yh, now=None):
    if not ART.exists():
        return 0
    now = now or datetime.now(timezone(timedelta(hours=9)))
    items = collect(yh)
    if len(items) < 8:
        print("超PayPay祭の記事：商品が少ないので入れ替えません", len(items)); return 0
    t = ART.read_text(encoding="utf-8")
    new = render(items, now.strftime("%Y/%m/%d"))
    t2, n = re.subn(r"<!--ypg-->.*?<!--/ypg-->", lambda _: new, t, count=1, flags=re.S)
    if n and t2 != t:
        ART.write_text(t2, encoding="utf-8")
    print(f"超PayPay祭の記事の商品を入れ替え：{len(items)}点")
    return len(items)


if __name__ == "__main__":
    cfg = load_config(Path(os.environ.get("CONFIG_BASE") or BASE))
    apply(Yahoo(cfg))

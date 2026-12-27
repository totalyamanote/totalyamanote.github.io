"""ファッションページ（fashion/）を、ゲームのページのように「人気ランキングTOP5＋ジャンル別」で作る。
楽天ウェブサービスの事実（商品名・価格・ポイント倍率・レビュー）だけ。毎朝クラウドが fashion.py のあとに実行する。
  - fashion/index.html の <!--fhub-->〜<!--/fhub--> を差し替え（ランキング＋ジャンル別4点ずつ）
  - fashion/<ジャンル>.html を作る（レビューが多い順12点）
使い方: python bot/fashion_hub.py （SITE_DIR=サイトのフォルダ）"""
from collections import Counter
import html, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from rakuten import RANKING_URL, SEARCH_URL, Rakuten, load_config  # noqa: E402
from fashion import ztile, brand, clean, kind_of, OTHER_NG, BAG_NG, SUMMER_NG, USED_NG, TYPES  # noqa: E402

SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
BASEURL = "https://totalyamanote.jp/"
esc = html.escape
MAX_PRICE = 0   # 人気ランキングなので価格の上限なし（2026-11-25 坂田さん）
GENRES = [("ワンピース", "onepiece", "ワンピース", "ワンピース"), ("ニット・セーター", "knit", "ニット", "ニット"), ("コート・アウター", "outer", "コート", "コート・アウター"),
          ("カーディガン", "cardigan", "カーディガン", "カーディガン"), ("スカート", "skirt", "スカート", "スカート"), ("パンツ", "pants", "パンツ", "パンツ"),
          ("ブラウス・トップス", "tops", "ブラウス", "ブラウス・トップス")]
GENRE_N = 24   # ジャンルごとのページに並べる数（2026-11-30 坂田さん「サイトも商品増やしながら」。12→24）
GENRES = []   # 服の楽天ジャンルは使わない（ZGENRES に統一・2026-12-20）
# 靴・バッグ・小物は、写真がきれいな ZOZOTOWN（Yahoo!ショッピング）の人気順（2026-11-30 に追加）：(名前, ページ名, 検索の言葉, 商品名にあるべき言葉, 外す言葉)
# 2026-12-20 持ち主「楽天とZOZOでランキングが違う。全部ZOZOで統一して」：服のジャンルも ZOZOTOWN（Yahoo!ショッピングの公式店）の人気順に
ZNG_CLOTHES = r"メンズ|MENS|ユニセックス|キッズ|ベビー|子供|マタニティ|水着|浴衣|パジャマ|ルームウェア|ペット|犬用|ぬいぐるみ|コスプレ|ハロウィン|下着|ブラジャー|ショーツ|ボクサー|ブリーフ|半袖|ノースリーブ|キャミ|タンクトップ|リネン|ラッシュガード"
ZGENRES = [
           ("ワンピース", "onepiece", ["ワンピース", "ニットワンピース"], r"ワンピース", ZNG_CLOTHES),
           ("ニット・セーター", "knit", ["ニット", "セーター", "ニットトップス"], r"ニット|セーター", ZNG_CLOTHES),
           ("コート・アウター", "outer", ["コート", "ダウンジャケット", "アウター"], r"コート|ダウン|ジャケット|アウター|ブルゾン", ZNG_CLOTHES),
           ("カーディガン", "cardigan", ["カーディガン"], r"カーディガン", ZNG_CLOTHES),
           ("スカート", "skirt", ["スカート", "ロングスカート"], r"スカート", ZNG_CLOTHES),
           ("パンツ", "pants", ["パンツ", "デニムパンツ", "ワイドパンツ"], r"パンツ|デニム|ジーンズ", ZNG_CLOTHES),
           ("ブラウス・トップス", "tops", ["ブラウス", "トップス", "スウェット"], r"ブラウス|トップス|シャツ|スウェット|カットソー|パーカー", ZNG_CLOTHES),
           ("ブーツ", "boots", ["ブーツ", "ショートブーツ", "ロングブーツ"], r"ブーツ", r"ブーツカット|ブーツキーパー|シューキーパー|インソール|中敷|靴下|ソックス|レイン"),
           ("スニーカー", "sneaker", ["スニーカー", "厚底スニーカー"], r"スニーカー", r"ソックス|靴下|靴紐|靴ひも|インソール|中敷|洗剤|クリーナー|ローファー|パンプス|ブーツ"),
           ("バッグ", "bag", ["ショルダーバッグ", "トートバッグ", "ハンドバッグ", "リュック"], r"バッグ|リュック", r"インナーバッグ|バッグインバッグ|チャーム|キーホルダー|ハンガー|ストラップのみ|エコバッグ|保冷|レジャー|スーツケース|財布|ポーチ|パソコン|PCバッグ|ゴルフ"),
           # 2026-11-30 坂田さん「商品もどんどん追加して」：冬の小物と靴
           ("マフラー・ストール", "muffler", ["マフラー", "ストール"], r"マフラー|ストール", r"手袋|帽子|イヤーマフ|バッグ|コート|ジャケット|ブルゾン|アウター|カーディガン|ケープ|クリップ|ホルダー|ワンピース|ニット帽|ベスト"),
           ("手袋", "gloves", ["手袋", "ミトン"], r"手袋|グローブ|ミトン", r"ゴルフ|野球|バイク|ボクシング|キッチン|鍋つかみ|スキー|スノボ|軍手|マフラー|ブーツ"),
           ("ローファー", "loafer", ["ローファー", "厚底ローファー"], r"ローファー", r"^\s*(?:スニーカー|パンプス|バレエ)|ソックス|靴下|インソール|中敷|通学|学生|スクール"),
           ("パンプス", "pumps", ["パンプス", "ポインテッドパンプス"], r"パンプス", r"^\s*スニーカー|ローファー|ソックス|靴下|インソール|中敷|ストッキング|通学|バンド単品|ブーツ"),
           ("財布", "wallet", ["二つ折り財布", "ミニ財布", "長財布"], r"財布|ウォレット", r"ウォレットチェーン|キーケース|スマホ|バッグ|ポシェット")]
BAD = re.compile(r"福袋|HAPPY BOX|福箱|ラッキーバッグ|訳あり|訳アリ|ベビー|キッズ|子供|マタニティ|ペット|犬|レギンス|ペチコート|腹巻|ナイトブラ|喪服|礼服|下着|インナー|ヒートテック|パジャマ|ルームウェア|スパッツ|タイツ|ショーツ|ブラ付|エプロン|白衣|スクラブ|コスプレ|着る毛布")


def img_of(x):
    imgs = x.get("mediumImageUrls") or []
    if not imgs:
        return ""
    u = imgs[0] if isinstance(imgs[0], str) else imgs[0].get("imageUrl", "")
    return re.sub(r"_ex=\d+x\d+", "_ex=300x300", u)


def ok(x, min_rev, min_avg):
    n = x["itemName"]
    p = int(x.get("itemPrice") or 0)
    if not (p > 0) or BAD.search(n) or BAG_NG.search(n) or SUMMER_NG.search(n) or OTHER_NG.search(n):
        return False
    if USED_NG.search(n + " " + (x.get("itemCaption") or "")):
        return False
    if int(x.get("reviewCount") or 0) < min_rev or float(x.get("reviewAverage") or 0) < min_avg:
        return False
    if kind_of(clean(n)[0]) == "その他":
        return False
    return bool(img_of(x))


def item(x, rank=None):
    nm, sale = clean(x["itemName"])
    nm = re.sub(r"\d+\s*[%％]\s*OFF[!！]*|最大\d+[%％]OFF|半額|[!！]{1,}", " ", nm)
    nm = re.sub(r"\d+/\d+\([^)]*\)\d+:\d+[迄まで]*|メール便不可|メール便OK|送料無料", " ", nm)
    nm = re.sub(r"\s+", " ", nm).strip()
    nm = tidy(nm)
    nm = nm[:30] + ("…" if len(nm) > 30 else "")
    pr = int(x.get("pointRate") or 1)
    p = int(x["itemPrice"])
    return {"name": nm, "sale": sale, "price": p, "pr": pr, "pt": p * pr // 100, "rc": int(x.get("reviewCount") or 0), "av": float(x.get("reviewAverage") or 0),
            "img": img_of(x), "brand": "" if CLAIM.search(brand(x["itemName"])) or NOT_BRAND.fullmatch(brand(x["itemName"])) else brand(x["itemName"]), "url": x.get("affiliateUrl") or x["itemUrl"], "shop": x.get("shopName", ""), "kind": kind_of(clean(x["itemName"])[0]), "code": x["itemCode"], "rank": rank}


CLAIM = re.compile(r"[-−ー]?\s*\d+\s*(?:kg|㎏|キロ)見え|全?骨格(?:対応)?|着?細見え|着[やや痩]せ|すっきり見せ|脚?すっきり|脚長(?:効果)?|美脚(?:魅せ)?|スタイルアップ")   # 体型の効果をうたう言葉は商品名から外す（2026-12-05）


NOT_BRAND = re.compile(r"レディース|レディス|発熱|ニット|セーター|コート|アウター|ワンピース|スカート|パンツ|カーディガン|ロング|ショート|秋冬|冬")   # ブランド欄に出さない、種類などの言葉


def tidy(nm):
    nm = CLAIM.sub(" ", nm)
    nm = re.sub(r"「[^」]*」|『[^』]*』|【[^】]*】|\([^)]*\)?|（[^）]*）|[「」『』]", " ", nm)
    return re.sub(r"\s+", " ", nm).strip()


def off_pct(price, default):
    try:
        return round((default - price) * 100 / default) if default and default > price else 0
    except Exception:
        return 0


def price_html(c):
    """値段の横に「◯%OFF」、その下にポイントの％とpt（2026-11-25 坂田さん）。"""
    off = f"<b class=off>{c['off']}%OFF</b>" if c.get("off") else (f"<b class=off>{c['sale']}%OFF</b>" if c.get("sale") else "")
    pt = ""
    # レディースファッションはポイントを出さない（2026-12-11 坂田さん）
    return f"<span class=yenrow><span class=yen>¥{c['price']:,}</span>{off}</span>{pt}"


def dedup(xs, n):
    seen, out = set(), []
    for c in xs:
        k = re.sub(r"\s+", "", c["name"])[:16]
        if k in seen:
            continue
        seen.add(k); out.append(c)
        if len(out) >= n:
            break
    return out


def ranking(api):
    out = []
    for page in range(1, 9):
        try:
            d = api._get(RANKING_URL, {"genreId": "100371", "page": page})
        except Exception:
            break
        for x in d.get("Items", []):
            x = x.get("Item", x)
            if ok(x, 20, 4.0):
                out.append(item(x, int(x["rank"])))
    out.sort(key=lambda c: c["rank"])
    return dedup(out, 5)


def pkeys(c):
    """同じ商品かを見分ける手がかり（写真と、ブランド＋商品名の頭）。"""
    return {re.sub(r"\?.*", "", c["img"]).rsplit("/", 1)[-1], re.sub(r"[\s…・/／]", "", (c.get("brand") or "") + c["name"]).lower()[:24]}


def unique(xs, n, seen):
    """ほかの段・ほかのジャンルに出した商品を除いて、上から n 点。選んだ商品は seen に足す（2026-11-30 坂田さん「重複紹介はさけて」）。"""
    out = []
    for c in xs:
        k = pkeys(c)
        if k & seen:
            continue
        seen |= k; out.append(c)
        if len(out) >= n:
            break
    return out


def genre_items(api, kw, label, n, seen=None):
    """ジャンル1つ分。まずレビュー30件・★4.2以上、足りないぶんは10件・★4.0以上で足す。"""
    seen = set() if seen is None else seen
    found = []
    for pg in range(1, 7):
        try:
            d = api._get(SEARCH_URL, {"keyword": kw + " レディース", "genreId": "100371", "sort": "-reviewCount", "hits": 30, "page": pg, "availability": 1, "NGKeyword": "中古 メンズ キッズ 福袋"})
        except Exception:
            continue
        found += [x.get("Item", x) for x in d.get("Items", [])]
    out = []
    for min_rev, min_avg in ((30, 4.2), (10, 4.0)):
        for x in found:
            if not ok(x, min_rev, min_avg):
                continue
            c = item(x)
            if kind_of(clean(x["itemName"])[0]) != label and label not in c["name"]:
                continue
            out.append(c)
        if len(unique(dedup(out, 999), n, set(seen))) >= n:
            break
    return unique(dedup(out, 999), n, seen)


def card(c, badge=""):
    rk = int(re.sub(r"\D", "", badge) or 0) if badge else None
    return ztile(c, rk or None)


CSS = ("<style id=fhcss>.fcs{grid-template-columns:repeat(auto-fill,minmax(160px,1fr))!important}.fcs .card .nm{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;min-height:2.8em}.fcs .card img{aspect-ratio:3/4;object-fit:cover}"
       ".rkn{position:absolute;top:6px;left:6px;z-index:2;background:#f59e0b;color:#111;font-weight:900;font-size:16px;min-width:28px;height:28px;border-radius:99px;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 4px rgba(0,0,0,.3)}.fcs .rkn~.hot{top:auto;bottom:112px;left:10px}"
       ".fgchips{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 4px}.fgchips a{background:#be185d;color:#fff!important;border-radius:99px;padding:7px 14px;font-weight:800;font-size:13px;text-decoration:none}"
       ".fsts{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px;margin:8px 0}.fst{display:flex;flex-direction:column;gap:2px;border:1px solid var(--line);border-radius:10px;padding:10px 12px;text-decoration:none;color:inherit;background:var(--card)}.fst b{font-size:14px}.fst small{font-size:12px;color:var(--mut)}.fst.amz{border-color:#ff9900}.yenrow{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.off{background:#d6336c;color:#fff;border-radius:99px;padding:1px 8px;font-size:12px}.fmore{display:inline-block;text-decoration:none;font-weight:800;font-size:13px;color:#be185d;border:2px solid #be185d;border-radius:99px;padding:5px 16px;margin:0 0 8px}</style>")


YAHOO_API = "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"


def yahoo_items(cfg, n=8):
    """Yahoo!ショッピングのレディースファッション（ジャンル2494）の人気順。リンクはバリューコマース。価格上限なし。"""
    y = (cfg or {}).get("yahoo", {})
    appid = os.environ.get("YAHOO_APP_ID") or y.get("app_id", "")
    sid, pid = str(y.get("vc_sid", "")), str(y.get("vc_pid", ""))
    if not (appid and sid and pid):
        return []
    vc = f"https://ck.jp.ap.valuecommerce.com/servlet/referral?sid={sid}&pid={pid}&vc_url="
    out = []
    for pg in (1, 2):
        q = {"appid": appid, "genre_category_id": "2494", "results": 50, "start": 1 + (pg - 1) * 50, "sort": "-score", "in_stock": "true", "condition": "new",
             "affiliate_type": "vc", "affiliate_id": vc}
        try:
            req = urllib.request.Request(YAHOO_API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "yamanote/1.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.load(r)
        except Exception:
            continue
        time.sleep(1.0)
        for h in d.get("hits", []):
            if not str(h.get("url", "")).startswith("https://ck.jp.ap.valuecommerce.com/"):
                continue
            nm0 = h.get("name", "")
            rv = h.get("review") or {}
            if int(rv.get("count") or 0) < 20 or float(rv.get("rate") or 0) < 4.0 or BAD.search(nm0) or BAG_NG.search(nm0) or SUMMER_NG.search(nm0) or OTHER_NG.search(nm0) or USED_NG.search(nm0):
                continue
            nm, sale = clean(nm0)
            nm = re.sub(r"\s+", " ", re.sub(r"\d+/\d+\([^)]*\)\d+:\d+[迄まで]*|メール便不可|メール便OK|送料無料|\d+\s*[%％]\s*OFF[!！]*|[!！]+", " ", nm)).strip()
            nm = tidy(nm)
            if kind_of(nm) == "その他":
                continue
            price = int(h.get("price") or 0)
            po = h.get("point") or {}
            pt = int(po.get("amount") or 0) + int(po.get("bonusAmount") or 0)
            img = ((h.get("image") or {}).get("medium") or "").replace("/i/g/", "/i/l/")
            if not img or price <= 0:
                continue
            out.append({"name": nm[:30] + ("…" if len(nm) > 30 else ""), "sale": "", "price": price, "pr": max(1, round(pt * 100 / price)) if price else 1, "pt": pt, "rc": int(rv.get("count") or 0), "av": float(rv.get("rate") or 0),
                        "img": img, "url": h["url"], "kind": kind_of(nm), "shop": (h.get("seller") or {}).get("name", ""), "code": "y:" + str(h.get("code", "")), "rank": None, "yahoo": True})
    return dedup(out, n)


def card_y(c):
    return (f"<a class=card href='{esc(c['url'])}' rel='sponsored nofollow noopener' target=_blank><img src='{esc(c['img'])}' alt='{esc(c['name'])}' loading=lazy>"
            f"<span class=nm>{esc(c['name'])}</span>{price_html(c)}"
            + f"<span class=rv>⭐{c['av']:.1f}（{c['rc']:,}件）</span><span class='go ygo'>Yahoo!で見る →</span></a>")


def stores_block(cfg):
    """ほかのお店（提携済みのファッション・百貨店）へのボタン。リンクは bot/data/fashion_stores.json（管理画面で取得したアフィリエイトURL）。Amazonは売れ筋ページへ。"""
    items = []
    tag = (cfg or {}).get("amazon_tag", "")
    amz = "https://www.amazon.co.jp/gp/bestsellers/fashion/" + (f"?tag={tag}" if tag else "")
    items.append(("Amazonファッション", "売れ筋ランキングを見る", amz, "amz"))
    try:
        for x in json.loads((BASE / "data" / "fashion_stores.json").read_text(encoding="utf-8")):
            if x.get("url"):
                items.append((x["name"], x.get("tag", ""), x["url"], x.get("cls", "")))
    except Exception:
        pass
    if not items:
        return ""
    cells = "".join(f"<a class='fst {c}' href='{esc(u)}' rel='sponsored nofollow noopener' target=_blank><b>{esc(n)}</b><small>{esc(t)}</small></a>" for n, t, u, c in items)
    return f"<div class=fsts>{cells}</div>"


YSTORES = [("マルイ（丸井）", "マルイ(丸井)Yahoo!店", "百貨店"), ("高島屋 ファッションスクエア", "タカシマヤファッションスクエア", "百貨店"), ("ZOZOTOWN", "ZOZOTOWN Yahoo!店", "ファッション通販"), ("Pierrot（ピエロ）", "Pierrot(ピエロ)Yahoo!店", "ガーリー・プチプラ")]


def _yget(appid, vc, q):
    q = dict(q, appid=appid, in_stock="true", condition="new", affiliate_type="vc", affiliate_id=vc)
    req = urllib.request.Request(YAHOO_API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "yamanote/1.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.load(r)
    time.sleep(1.0)
    return d


def yhit(h):
    """Yahoo!ショッピングの1件を表示用にする。出さないもの（条件に合わない・評価が低い）は None。"""
    if not str(h.get("url", "")).startswith("https://ck.jp.ap.valuecommerce.com/"):
        return None
    nm0 = h.get("name", "")
    rv = h.get("review") or {}
    if BAD.search(nm0) or BAG_NG.search(nm0) or SUMMER_NG.search(nm0) or OTHER_NG.search(nm0) or USED_NG.search(nm0):
        return None
    if int(rv.get("count") or 0) and float(rv.get("rate") or 0) < 3.8:
        return None
    nm, _ = clean(nm0)
    nm = tidy(re.sub(r"\s+", " ", re.sub(r"\d+/\d+\([^)]*\)\d+:\d+[迄まで]*|メール便不可|メール便OK|送料無料|\d+\s*[%％]\s*OFF[!！]*|[!！]+", " ", nm)).strip())
    img = ((h.get("image") or {}).get("medium") or "").replace("/i/g/", "/i/l/")
    price = int(h.get("price") or 0)
    if len(nm) < 9:
        nm = tidy(re.sub(r"\s+", " ", nm0)).strip()
    nm = re.sub(r"[ /／]+$", "", nm).strip()
    if not img or price <= 0 or len(nm) < 4:
        return None
    po = h.get("point") or {}
    pt = int(po.get("amount") or 0) + int(po.get("bonusAmount") or 0) + int(po.get("lyLimitedBonusAmount") or 0)
    return {"brand": ((h.get("brand") or {}).get("name") or "").strip(), "orig": (h.get("priceLabel") or {}).get("defaultPrice") or 0, "off": off_pct(price, (h.get("priceLabel") or {}).get("defaultPrice")), "name": nm[:30] + ("…" if len(nm) > 30 else ""), "full": nm0, "price": price, "pt": pt, "rc": int(rv.get("count") or 0), "av": float(rv.get("rate") or 0), "img": img, "url": h["url"]}


def zname(c):
    """ZOZOTOWNの商品名の重なり（「ショルダーバッグ バッグ バック …」）と、後ろに残る記号を外す。"""
    if c["brand"] == "ブランド登録なし":
        c["brand"] = ""
    nm = re.sub(r"^(\S*(?:バッグ|リュック|パック))((?:\s+(?:バッグ|バック|リュック))+)(?=\s|…|$)", r"\1", c["name"])
    nm = re.sub(r"^ミニ\s+二つ折り\s+二つ折り財布\s+財布", "ミニ二つ折り財布", nm)
    nm = re.sub(r"^(?:二つ折り\s+)?(二つ折り財布|三つ折り財布|長財布)\s+財布", r"\1", nm)
    nm = re.sub(r"^ミニ\s+財布", "ミニ財布", nm)
    c["name"] = re.sub(r"[\s×✕/／・|｜,、\-]+$", "", nm).strip() or c["name"]
    return c


UNDER = re.compile(r"ブラジャー|ノンワイヤー|ブラトップ|補正下着")


def popular(xs):
    """ZOZOTOWNの中の人気商品＝おすすめの上位から、レビューが多い順（2026-12-05 坂田さん「ZOZOのおすすめで。ZOZOTOWNの中での人気商品に」）。下着は出さない。"""
    return sorted((c for c in xs if not UNDER.search(c.get("full") or c["name"])), key=lambda c: -c.get("rc", 0))


def zozo_genres(cfg, n=GENRE_N, seen=None):
    """ZOZOTOWN（Yahoo!ショッピングの公式店）の、靴・バッグ・小物の人気商品（おすすめの中でレビューが多い順）。1ブランドは3点まで、検索の言葉ごとに順番に取って偏らせない。"""
    y = (cfg or {}).get("yahoo", {})
    appid = os.environ.get("YAHOO_APP_ID") or y.get("app_id", "")
    sid, pid = str(y.get("vc_sid", "")), str(y.get("vc_pid", ""))
    if not (appid and sid and pid):
        return {}
    vc = f"https://ck.jp.ap.valuecommerce.com/servlet/referral?sid={sid}&pid={pid}&vc_url="
    seen = set() if seen is None else seen
    out = {}
    for lab, slug, queries, need_rx, ng_rx in ZGENRES:
        lists = []
        for q in queries:
            try:
                d = _yget(appid, vc, {"seller_id": "zozo", "genre_category_id": "2494", "query": q, "results": 50, "sort": "-score"})
            except Exception as e:
                print("ZOZO検索失敗", q, str(e)[:60]); continue
            xs = [c for c in (yhit(h) for h in d.get("hits", [])) if c]
            lists.append(popular(c for c in xs if re.search(need_rx, c["full"]) and not re.search(ng_rx, c["full"])))
        picked, mine, per = [], set(), {}
        for i in range(max((len(x) for x in lists), default=0)):
            for xs in lists:
                if i >= len(xs) or len(picked) >= n:
                    continue
                c = xs[i]
                key, b = c["img"], c["brand"].lower()
                nkey = b + re.sub(r"\s+", "", c["name"])[:16]
                if key in mine or nkey in mine or (b and per.get(b, 0) >= 3) or pkeys(c) & seen:
                    continue
                mine.update((key, nkey)); per[b] = per.get(b, 0) + 1
                c = zname(c); seen |= pkeys(c); picked.append(c)
        out[slug] = sorted(picked, key=lambda c: -c.get("rc", 0))
    return out


def yahoo_store_sections(cfg, n=6, big=("ZOZOTOWN", "マルイ（丸井）", "高島屋 ファッションスクエア")):
    """Yahoo!ショッピングに出店している百貨店・ファッション通販（マルイ・高島屋・ZOZOTOWN・Pierrot）の人気商品。リンクはバリューコマース。"""
    y = (cfg or {}).get("yahoo", {})
    appid = os.environ.get("YAHOO_APP_ID") or y.get("app_id", "")
    sid, pid = str(y.get("vc_sid", "")), str(y.get("vc_pid", ""))
    if not (appid and sid and pid):
        return []
    vc = f"https://ck.jp.ap.valuecommerce.com/servlet/referral?sid={sid}&pid={pid}&vc_url="
    out = []
    for label, sname, tag in YSTORES:
        try:
            d = _yget(appid, vc, {"query": sname.split("(")[0] + " レディース", "genre_category_id": "2494", "results": 30})
            sellers = {(h.get("seller") or {}).get("name"): (h.get("seller") or {}).get("sellerId") for h in d.get("hits", [])}
            sidn = sellers.get(sname)
            if not sidn:
                continue
            d = _yget(appid, vc, {"seller_id": sidn, "genre_category_id": "2494", "results": 50, "sort": "-score"})
        except Exception:
            continue
        items = [c for c in (yhit(h) for h in d.get("hits", [])) if c]
        if label == "ZOZOTOWN":
            items = popular(items)
        items = dedup(items, 12 if label == "ZOZOTOWN" else (6 if label in big else n))
        if items:
            top = vc + urllib.parse.quote(f"https://store.shopping.yahoo.co.jp/{sidn}/", safe="")
            out.append((label, tag, top, items))
    return out


def stores_cards_block(sections, ranked=False):
    html_ = ""
    for label, tag, top, items in sections:
        cs = "".join(ztile(dict(c, av=c.get("av", 0)), (i if ranked else None)) for i, c in enumerate(items, 1))
        html_ += (f"<div class=zg>{cs}</div>"
                  f"<a class=zmore href='{esc(top)}' rel='sponsored nofollow noopener' target=_blank>{esc(label)}のアイテムをもっと見る ›</a>")
    return html_


SOFT = ("<style id=fsoft>body{background:#fff}main{color:#222}"
        "main h1{margin:6px 0 10px!important;padding:0!important;text-align:left;font-size:26px!important;letter-spacing:0;color:#222;background:none!important;border:0!important;font-weight:800}main h1::before,main h1::after{content:none!important}"
        "main h2{border:0!important;margin:34px 0 12px!important;padding:0!important;color:#222;font-size:20px;font-weight:800;display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px}main h2 small{font-size:12px;font-weight:400;color:#888}"
        "main h3{color:#222;font-size:16px}.chips2{border-bottom:1px solid #ddd;gap:0!important;margin:0 0 6px!important;overflow-x:auto;flex-wrap:nowrap!important;white-space:nowrap}.chips2 a{background:none!important;border:0!important;border-radius:0!important;box-shadow:none!important;color:#555!important;padding:10px 14px!important;font-weight:700;font-size:13px;border-bottom:2px solid transparent!important}.chips2 a:first-child{color:#222!important;border-bottom-color:#222!important}"
        ".fgchips a{background:#fff!important;color:#222!important;border:1px solid #ccc!important;border-radius:2px!important;padding:7px 14px;font-weight:700;font-size:13px;box-shadow:none}"
        ".zg{display:grid;grid-template-columns:repeat(4,1fr);gap:22px 12px;margin:0 0 6px;background:#fff;color:#000;padding:10px 0}@media (max-width:700px){.zg{grid-template-columns:repeat(3,1fr);gap:16px 0;margin:0 -16px 6px}.zc{padding:0}.zc>.zb,.zc>.zn,.zc>.zprow,.zc>.zpt,.zc>.zrv{padding:0 8px}.zi{aspect-ratio:1/1}.zb{font-size:12px;margin-top:6px}.zn{font-size:11px;-webkit-line-clamp:1;min-height:1.5em}.zp{font-size:15px}.zpt,.zrv{font-size:10px}.zorig{display:none}.zoff{font-size:10px;padding:2px 6px}.zrk{font-size:12px;min-width:20px}}"
        ".zc{display:flex;flex-direction:column;gap:3px;text-decoration:none;color:#000!important;min-width:0}.zi{position:relative;display:block;aspect-ratio:1/1;background:#fff;overflow:hidden}.zi img{width:100%;height:100%;object-fit:contain;display:block}"
        ".zoff{position:absolute;left:0;bottom:0;background:#e60012;color:#fff;font-size:11px;font-weight:700;padding:3px 8px}.zrk{position:absolute;left:0;top:0;background:#222;color:#fff;font-size:13px;font-weight:700;min-width:24px;padding:3px 7px;text-align:center}"
        ".zb{font-size:13px;font-weight:700;margin-top:6px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;letter-spacing:.02em}.zn{font-size:12px;color:#000;line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:3em}"
        ".zprow{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap}.zp{font-size:16px;font-weight:700}.zp.zred{color:#e60012}.zorig{font-size:11px;color:#999}.zpt,.zrv{font-size:11px;color:#000}.zrv{color:#000}.zrv small{color:#999}"
        ".zmore{display:block;text-align:center;border:1px solid #ccc;color:#222!important;text-decoration:none;font-size:13px;font-weight:700;padding:11px;margin:10px 0 4px}"
        ".fst{border:1px solid #ddd!important;border-radius:2px!important}"
        "@media (prefers-color-scheme:dark){body{background:#111}main{color:#eee}main h1,main h2,main h3{color:#eee}.chips2 a{color:#aaa!important}.chips2 a:first-child{color:#fff!important;border-bottom-color:#fff!important}.fgchips a,.zmore{background:#111!important;color:#eee!important;border-color:#444!important}}</style>")


def stamp_html():
    """価格を取った日時（ページに見える形で出す。2026-11-28 坂田さん「日付も最新に・毎日変更しといて」）。"""
    return (f"<p class=fstamp style='font-size:12px;color:#665d55;margin:0 0 8px'>価格・レビューは{datetime.now().strftime('%Y/%m/%d %H:%M')}時点のものです。"
            "最新はお店のページでご確認ください。</p>")


LOCO_NG = re.compile(r"ナース|メディカル|学生|通学|上履き|上靴|スクール|白運動靴|作業靴|インソール|中敷き|靴紐|靴ひも|シューケア|防水スプレー|靴べら|ジュニア|JR |\bJR\b|ジャージ")


def locondo_items(api, n=6):
    """ロコンドの楽天市場公式店（shopCode=locondo）の、レディースの靴と服。レビューが多い順（2026-11-29 坂田さん「ロコンドも使ってな 売れサイトだから」）。
    靴の店なので靴を中心に、同じ種類は2点まで・同じブランドは1点まで。"""
    kinds = [("スニーカー", r"スニーカー"), ("ブーツ", r"ブーツ"), ("パンプス", r"パンプス"), ("ローファー", r"ローファー|革靴"), ("コート・アウター", r"コート|ダウン|ジャケット|アウター"), ("ニット", r"ニット|セーター"), ("バッグ", r"バッグ|リュック")]
    out, seen_b, count = [], set(), {}
    pool = []
    for kw in ("レディース スニーカー", "レディース ブーツ", "レディース パンプス", "レディース コート"):
        try:
            d = api._get(SEARCH_URL, {"shopCode": "locondo", "keyword": kw, "sort": "-reviewCount", "hits": 30, "availability": 1})
        except Exception:
            continue
        pool += [x.get("Item", x) for x in d.get("Items", [])]
    for x in sorted(pool, key=lambda i: -int(i.get("reviewCount") or 0)):
        nm = x["itemName"]
        if BAD.search(nm) or SUMMER_NG.search(nm) or USED_NG.search(nm) or LOCO_NG.search(nm) or re.search(r"キッズ|ベビー|メンズ|MEN'S", nm):
            continue
        if int(x.get("reviewCount") or 0) < 5 or float(x.get("reviewAverage") or 0) < 4.2 or not img_of(x):
            continue
        kind = next((k for k, rx in kinds if re.search(rx, nm)), "")
        if not kind or count.get(kind, 0) >= 2:
            continue
        c = item(x)
        c["img"] = re.sub(r"_ex=\d+x\d+", "_ex=500x500", c["img"])
        c["brand"], c["name"] = loco_name(nm)
        if c["brand"].lower() in seen_b:
            continue
        seen_b.add(c["brand"].lower()); count[kind] = count.get(kind, 0) + 1
        out.append(c)
        if len(out) >= n:
            break
    return out


def loco_name(raw):
    """ロコンドの商品名（「ブランドのかな ブランドの英字 商品名 （色）」）を、ブランドと商品名に分ける。"""
    s = re.sub(r"\[[^\]]*\]|【[^】]*】|＜[^＞]*＞", " ", raw)
    s = re.sub(r"（[^）]*）|\([^)]*\)", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    m = re.match(r"(?:[ァ-ヶー・]+\s)+([A-Za-z][A-Za-z0-9.&'\- ]*?[A-Za-z])\s+(?=[ぁ-んァ-ヶ一-龠]|[A-Za-z]*\d)", s)   # かな → 英字の順
    tail = re.search(r"\s([A-Za-z]{4,})$", s)
    if m:
        b, rest = m.group(1).strip(), s[m.end():].strip()
    elif tail and not re.match(r"[A-Za-z]", s):   # ブランド名が最後にある形
        b, rest = tail.group(1), s[:tail.start()].strip()
    else:
        parts = s.split(" ", 1)
        b, rest = parts[0], (parts[1] if len(parts) > 1 else parts[0])
    rest = rest or s
    return b, rest[:30] + ("…" if len(rest) > 30 else "")


def locondo_block(cfg, items):
    if len(items) < 3:
        return ""
    y = (cfg or {}).get("yahoo", {})
    aff = os.environ.get("RAKUTEN_AFFILIATE_ID") or (cfg or {}).get("affiliate_id", "")
    top = f"https://hb.afl.rakuten.co.jp/hgc/{aff}/?pc=" + urllib.parse.quote("https://www.rakuten.co.jp/locondo/", safe="")
    more = f"<a class=zmore href='{esc(top)}' rel='sponsored nofollow noopener' target=_blank>ロコンドのアイテムをもっと見る（楽天市場） ›</a>"
    sid, pid = str(y.get("vc_sid", "")), str(y.get("vc_pid", ""))
    if sid and pid:
        u = f"https://ck.jp.ap.valuecommerce.com/servlet/referral?sid={sid}&pid={pid}&vc_url=" + urllib.parse.quote("https://store.shopping.yahoo.co.jp/locondo-shopping/", safe="")
        more += f"<a class=zmore href='{esc(u)}' rel='sponsored nofollow noopener' target=_blank>Yahoo!のロコモール（ロコンド）を見る ›</a>"
    return (f"<h2 id=locondo>ロコンドの靴・ファッション<small>楽天市場の公式店・レビューが多い順</small></h2><div class=zg>{''.join(ztile(c) for c in items)}</div>{more}")


def zozo_official():
    """ZOZOTOWN公式の売れ筋ランキング（tools/zozo_rank.py が作る data/zozo_rank.json）。物販トップから移した（2026-12-09 持ち主「ファッションはファッションページに統合」）。
    順位は日々変わるので、調べて7日を過ぎたら出さない。"""
    try:
        d = json.loads((BASE / "data" / "zozo_rank.json").read_text(encoding="utf-8"))
        checked = datetime.strptime(d["checked"], "%Y-%m-%d")
    except Exception:
        return ""
    if (datetime.now() - checked).days > 7:
        return ""
    md, out = f"{checked.month}/{checked.day}", ""
    for i, g in enumerate(d.get("genres", [])):
        tiles = "".join(ztile({"name": tidy(it["name"]) or it["name"], "brand": it.get("brand", ""), "price": it["price"], "img": it["image"], "url": it["url"]}, it["rank"]) for it in g["items"][:6])
        hid = " id=zrank" if i == 0 else ""
        out += (f"<h2{hid}>{esc(g['cat'])}の売れ筋<small>ZOZOTOWN公式ランキング（レディース・{md}時点）</small></h2>"
                f"<div class=zg>{tiles}</div>")
    return out


def all_genres():
    """画面に出すジャンル：(名前, ページ名, 取り先)。服は楽天市場、靴・バッグ・小物は ZOZOTOWN。"""
    out = [(g[0], g[1], "rakuten") for g in GENRES] + [(g[0], g[1], "zozo") for g in ZGENRES]
    try:   # 検索の多いジャンルから並べる（data/fashion_trend.json・2026-12-09 持ち主「掲載する商品はGoogleトレンドが前提」）
        v = json.loads((BASE / "data" / "fashion_trend.json").read_text(encoding="utf-8"))["values"]
    except Exception:
        return out
    return sorted(out, key=lambda g: -v.get(g[1], 0))


def build_hub(rank5, gen, yh=None, cfg=None, ys=None, loco=""):
    """並び（2026-11-25 坂田さん）：人気ランキング → ZOZOTOWN（Yahoo!）→［楽天ファッション（インフルエンサー発）＝fashion.pyの段］→ マルイ（Yahoo!）→ ジャンル別・ほかのお店。
    前半を <!--fhub-->、後半を <!--fhub2--> に出す。"""
    by = {lab: (tag, top, items) for lab, tag, top, items in (ys or [])}

    def sect(hid, title, lab, sl=None):
        if lab not in by:
            return ""
        tag, top, items = by[lab]
        if sl is not None:
            items = items[sl]
        return f"<h2 id={hid}>{title}</h2>" + stores_cards_block([(lab, tag, top, items)])
    first = f"<!--fhub-->{CSS}{SOFT}{stamp_html()}"
    zz = by.get("ZOZOTOWN")
    if zz and len(zz[2]) >= 6:
        # 一番上＝ZOZOTOWNの人気商品の上位6（おすすめの中でレビューが多い順。2026-12-05）。下の段は7点目以降
        first += "<h2 id=ranking>ZOZOTOWNの人気商品<small>おすすめの中でレビューが多い順（Yahoo!ショッピング内の店）</small></h2>" + stores_cards_block([("ZOZOTOWN", zz[0], zz[1], zz[2][:6])], ranked=True)
    else:
        rk = "".join(card(c, f"<span class=rkn>{i}</span>") for i, c in enumerate(rank5, 1))
        if rk:
            first += f"<h2 id=ranking>人気ランキング</h2><div class=zg>{rk}</div>"
        first += sect("zozo", "ZOZOTOWN（Yahoo!ショッピング）", "ZOZOTOWN")
    chips = "".join(f"<a href='#g-{s_}'>{esc(l)}</a>" for l, s_, _ in all_genres() if len(gen.get(s_) or []) >= 6)
    _shown = set()
    for _l, _t, _tp, _it in (ys or []):
        if _l in ("ZOZOTOWN", "マルイ（丸井）", "高島屋 ファッションスクエア"):
            for _c in _it:
                _shown |= pkeys(_c)
    # 売れ筋とジャンル別を1本に統一（2026-12-20 持ち主「統合してくれ・ユーザーファーストに」）：ジャンルを選ぶ→そのジャンルの人気順1〜6位
    first += (f"<h2 id=genres>ジャンル別の人気ランキング<small>レビューが多い順に1位から6位（ジャンルは検索の多い順）</small></h2>"
              f"<div class=fgchips>{chips}</div>")
    for lab, slug, src in all_genres():
        its = [c for c in (gen.get(slug) or []) if not (pkeys(c) & _shown)]   # 上の段に出した商品は出さない（重複なし）
        if len(its) < 6:
            its = gen.get(slug) or []
        if not its:
            continue
        for _c in its[:6]:
            _shown |= pkeys(_c)
        first += (f"<h3 id=g-{slug} style='font-size:16px;margin:18px 0 4px'>{esc(lab)}の人気ランキング</h3>"
                  f"<div class=zg>{''.join(card(c, f'<span class=rkn>{n}</span>') for n, c in enumerate(its[:6], 1))}</div>"
                  f"<a class=fmore href='{slug}.html'>{esc(lab)}をもっと見る ›</a>")
    first += loco + "<!--/fhub-->"
    second = "<!--fhub2-->" + sect("marui", "マルイ（Yahoo!ショッピング）", "マルイ（丸井）") + sect("takashimaya", "高島屋 ファッションスクエア（Yahoo!ショッピング）", "高島屋 ファッションスクエア")
    rest = [(l, t, tp, it) for l, t, tp, it in (ys or []) if l not in ("ZOZOTOWN", "マルイ（丸井）", "高島屋 ファッションスクエア")]
    sb = stores_block(cfg)
    if rest or sb:
        second += "<h2 id=stores>ほかのお店</h2>" + sb
        for l, t, tp, it in rest:
            second += f"<h3 style='font-size:16px;margin:16px 0 2px'>{esc(l)}<small>　{esc(t)}</small></h3>" + stores_cards_block([(l, t, tp, it)])
    return first, second + "<!--/fhub2-->"


def genre_summary(its, src="rakuten"):
    """一覧の一番上の「ひと目で分かる」まとめ（2026-12-04 坂田さん「サイト 全ページ」）。出ている商品の数字だけ。"""
    pr = sorted(c["price"] for c in its)
    lis = [f"{len(its)}点の価格は<b>¥{pr[0]:,}〜¥{pr[-1]:,}</b>（真ん中は¥{pr[len(pr) // 2]:,}）"]
    off = [c for c in its if c.get("off")]
    if off:
        lis.append(f"値引き表示があるのは<b>{len(off)}点</b>")
    rv = [(i, c) for i, c in enumerate(its, 1) if c.get("rc")]
    if rv and src != "rakuten":   # どちらの欄もレビューが多い順なので、件数だけ書く
        lis.append(f"レビューは多いもので<b>{max(c['rc'] for _, c in rv):,}件</b>")
    names = Counter(c["brand"] for c in its if src != "rakuten" and c.get("brand") and c["brand"] != "ブランド登録なし")   # 楽天の欄はブランド名が取れないので書かない
    top = [f"{esc(b)}（{n}点）" for b, n in names.most_common(3) if n >= 2]
    if top:
        lis.append("多いブランド：" + "、".join(top))
    return ("<div style='border:1px solid #e7e5e4;border-radius:12px;padding:8px 14px;margin:8px 0'>"
            "<ul style='margin:0;padding-left:18px;font-size:14px;line-height:1.9;overflow-wrap:anywhere'>" + "".join(f"<li>{s}</li>" for s in lis) + "</ul></div>")


SEO_HEAD = {
    "knit": ("レディース ニット人気ランキング{n}点｜価格とレビュー｜ZOZOTOWNのおすすめ｜やまのて",
             "【{d}更新】レディースのニット・セーター{n}点をZOZOTOWNのおすすめからレビューが多い順に。価格は¥{lo}〜¥{hi}。商品ごとの価格・レビュー件数を並べて比べられます。"),
    "muffler": ("ZOZOTOWNのレディースマフラー人気{n}点｜価格とレビュー【{d}更新】｜やまのて",
                "【{d}更新】ZOZOTOWNのマフラー・ストール（レディース）{n}点を¥{lo}〜¥{hi}で一覧。Yahoo!ショッピング内の店のおすすめから、レビューが多い順にブランド・割引つき。"),
    "bag": ("ZOZOTOWNのレディースバッグ人気{n}点｜価格とレビュー【{d}更新】｜やまのて",
            "【{d}更新】ZOZOTOWNのレディースバッグ{n}点を¥{lo}〜¥{hi}で一覧。Yahoo!ショッピング内の店のおすすめから、レビューが多い順にブランド・割引つき。"),
}


def seo_blocks(lab, slug, its, src):
    """ジャンルページの下に足す、検索に拾われやすい3つの段（価格帯の表・よくある質問・関連ジャンル）。数字はすべてこのページの商品から計算（2026-12-20 いい葬儀型）。"""
    if len(its) < 3:
        return {}, ""
    pr = sorted(c["price"] for c in its)
    lo, hi, mid = pr[0], pr[-1], pr[len(pr) // 2]
    q1, q2 = pr[len(pr) // 3], pr[2 * len(pr) // 3]
    bands = [(f"¥{lo:,}〜¥{q1:,}", [c for c in its if c["price"] <= q1]),
             (f"¥{q1 + 1:,}〜¥{q2:,}", [c for c in its if q1 < c["price"] <= q2]),
             (f"¥{q2 + 1:,}〜¥{hi:,}", [c for c in its if c["price"] > q2])]
    rows = ""
    for rng, xs in bands:
        if not xs:
            continue
        best = max(xs, key=lambda c: c.get("rc", 0))
        rows += (f"<tr><td style='padding:6px 8px;border-bottom:1px solid #eee'>{rng}</td><td style='padding:6px 8px;border-bottom:1px solid #eee'>{len(xs)}点</td>"
                 f"<td style='padding:6px 8px;border-bottom:1px solid #eee'>{esc(((best.get('brand') or '') + ' ' + best['name'])[:28])}</td></tr>")
    d = datetime.now()
    bands_html = (f"<h2 id=kakaku>{esc(lab)}の価格帯別の目安<small>{d.month}/{d.day}時点</small></h2>"
                  "<div style='overflow-x:auto'><table style='border-collapse:collapse;font-size:14px;width:100%'><tr style='text-align:left;color:#665d55'><th style='padding:6px 8px'>価格帯</th><th style='padding:6px 8px'>点数</th><th style='padding:6px 8px'>この価格帯でレビューが多い商品</th></tr>"
                  + rows + "</table></div>")
    mall = "楽天市場" if src == "rakuten" else "Yahoo!ショッピング（ZOZOTOWN）"
    qa = [(f"レディースの{lab}の相場はいくらですか？", f"このページの人気{len(its)}点では、¥{lo:,}〜¥{hi:,}が目安で、真ん中は¥{mid:,}です（{d.month}/{d.day}時点）。"),
          (f"{lab}はどこで買えますか？", f"{mall}の商品ページから買えます。各商品のボタンから、その時点の価格を確認できます。"),
          (f"このランキングはどう決めていますか？", "ZOZOTOWNのおすすめの商品を、レビューの件数が多い順に並べています。価格とレビュー件数は毎朝取り直し、商品の入れ替えは週2回（火・土）です。")]
    faq_html = f"<h2 id=faq>{esc(lab)}のよくある質問</h2>" + "".join(
        f"<h3 style='font-size:15px;margin:14px 0 4px'>{esc(q)}</h3><p style='margin:0 0 6px;font-size:14px;line-height:1.8'>{esc(a)}</p>" for q, a in qa)
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    others = [(l, sl) for l, sl, _ in all_genres() if sl != slug and (SITE / "fashion" / f"{sl}.html").exists()][:8]
    rel = ("<h2 id=kanren>ほかのジャンルも見る</h2><div class=fgchips>" +
           "".join(f"<a href='{sl}.html'>レディース{esc(l)}の人気ランキング</a>" for l, sl in others) + "</div>") if others else ""
    return {"bands": bands_html, "faq": faq_html, "rel": rel}, f"<script type=application/ld+json>{json.dumps(ld, ensure_ascii=False)}</script>"


def build_genre_page(index_html, lab, slug, its, src="rakuten"):
    """index.html の外枠（head・ヘッダー・フッター）を使って、ジャンルごとのページを作る。"""
    head = index_html[: index_html.index("<h1")]
    tail = index_html[index_html.index("<!--/fhub2-->") + len("<!--/fhub2-->"):]
    url = BASEURL + f"fashion/{slug}.html"
    mall = "楽天市場" if src == "rakuten" else "ZOZOTOWN"
    title = f"レディース {lab}の人気ランキング【{datetime.now().year}年】{mall}｜やまのて ファッション"   # 検索される言葉を先頭に（2026-11-29）
    if src == "rakuten":
        desc = f"楽天市場のレディースファッション「{lab}」を、レビューが多い順に{len(its)}点。価格・レビューつき。{datetime.now().strftime('%m/%d')}時点。"
    else:
        desc = f"ZOZOTOWNの人気のレディース{lab}{len(its)}点を、レビューが多い順に（Yahoo!ショッピング内の店のおすすめから）。ブランド・価格・割引つき。{datetime.now().strftime('%m/%d')}時点。"
    if its and slug not in SEO_HEAD:   # 全ジャンル：相場の数字と更新日を題名に（2026-12-20 いい葬儀型：数字入りの題名・説明）
        _pr = sorted(c["price"] for c in its)
        _d = f"{datetime.now().month}/{datetime.now().day}"
        title = f"レディース{lab}の人気{len(its)}点｜相場¥{_pr[0]:,}〜¥{_pr[-1]:,}【{_d}更新】ZOZOTOWN"
        desc = (f"ZOZOTOWNのレディース{lab}、人気{len(its)}点の相場は¥{_pr[0]:,}〜¥{_pr[-1]:,}（真ん中は¥{_pr[len(_pr) // 2]:,}）。"
                f"レビューが多い順にブランド・価格・割引つき。毎朝更新、{_d}時点。")
    if slug in SEO_HEAD:   # 検索で表示されるのに押されないページだけ、検索の言葉と数字を先頭に（2026-12-06）
        pr = sorted(c["price"] for c in its)
        title, desc = (t.format(n=len(its), lo=f"{pr[0]:,}", hi=f"{pr[-1]:,}", d=f"{datetime.now().month}/{datetime.now().day}") for t in SEO_HEAD[slug])
    head = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(title)}</title>", head, 1, re.S)
    head = re.sub(r"<meta name=description content='[^']*'>", lambda m: f"<meta name=description content='{esc(desc)}'>", head, 1)
    head = re.sub(r"<link rel=canonical href='[^']*'>", f"<link rel=canonical href='{url}'>", head, 1)
    head = re.sub(r'<meta property=og:title content="[^"]*">', lambda m: f'<meta property=og:title content="{esc(title)}">', head, 1)
    head = re.sub(r'<meta property=og:description content="[^"]*">', lambda m: f'<meta property=og:description content="{esc(desc)}">', head, 1)
    head = re.sub(r"<meta property=og:url content='[^']*'>", f"<meta property=og:url content='{url}'>", head, 1)
    head = re.sub(r'<script type="?application/ld\+json"?>.*?</script>', "", head, flags=re.S)
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "トップ", "item": BASEURL}, {"@type": "ListItem", "position": 2, "name": "やまのて ファッション", "item": BASEURL + "fashion/index.html"},
        {"@type": "ListItem", "position": 3, "name": lab, "item": url}]}
    il = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{lab}の人気ランキング", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": c["name"], "url": c["url"]} for i, c in enumerate(its, 1)]}
    ld = "".join(f"<script type=application/ld+json>{json.dumps(o, ensure_ascii=False)}</script>" for o in (bc, il))
    head = head.replace("</head>", ld + "</head>", 1) if "</head>" in head else head
    chips = "".join(f"<a href='{s}.html'>{esc(l)}</a>" for l, s, _ in all_genres() if s == slug or (SITE / "fashion" / f"{s}.html").exists())
    cards = "".join(card(c, f"<span class=rkn>{i}</span>") for i, c in enumerate(its, 1))
    nav = (f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='../index.html'>トップ</a> › <a href='index.html'>やまのて ファッション</a> › {esc(lab)}</nav>")
    head = re.sub(r"<nav class=bc.*?</nav>", lambda m: nav, head, 1, re.S)
    shop = "楽天市場" if src == "rakuten" else "ZOZOTOWN・Yahoo!ショッピング"
    link_mall = "楽天市場" if src == "rakuten" else "Yahoo!ショッピング"
    h1 = f"{esc(lab)}の人気ランキング（{shop}）" if src == "rakuten" else f"ZOZOTOWNの人気{esc(lab)}"
    basis = "" if src == "rakuten" else "<p style='font-size:12px;color:#665d55;margin:0 0 6px'>Yahoo!ショッピング内のZOZOTOWNのおすすめから、レビューが多い順に並べています。</p>"
    extra, faq_ld = seo_blocks(lab, slug, its, src)
    if faq_ld:
        head = head.replace("</head>", faq_ld + "</head>", 1) if "</head>" in head else head
    _n = len(its)
    body = (f"<h1 style='font-size:20px;margin:10px 0 6px'>{h1}</h1>{basis}"
            f"{CSS}{SOFT}<div class=fgchips><a href='index.html'>ファッショントップ</a>{chips}</div>"
            f"<h2 id=souba>{esc(lab)}の相場は？ 人気{_n}点の価格</h2>{genre_summary(its, src)}{stamp_html()}"
            f"{extra.get('bands', '')}"
            f"<section><h2 id=ranking>{esc(lab)}の人気ランキング{_n}点<small>レビューが多い順</small></h2><div class=zg>{cards}</div>"
            f"<p class=meta style='font-size:12px'>PR｜{link_mall}へのリンクはアフィリエイト広告です。商品ページで最新の価格をご確認ください。</p></section>"
            f"{extra.get('faq', '')}{extra.get('rel', '')}")
    (SITE / "fashion" / f"{slug}.html").write_text(head + body + tail, encoding="utf-8")


# ---- 商品の入れ替えは週2回（火・土）。価格・レビューは毎朝取り直す（2026-12-20 持ち主「ファッションも週2回の入れ替えで、カードの形に」） ----
HUB_CACHE = BASE / "data" / "fashion_hub_cache.json"


def hub_slot():
    from datetime import date, timedelta
    n, d = 0, date(2026, 12, 20)
    while d < date.today():
        d += timedelta(days=1)
        if d.weekday() in (1, 5):
            n += 1
    return f"w{n}z"   # z＝ZOZOTOWNに統一した版（2026-12-20）


def ikey(c):
    return re.sub(r"\?.*", "", c.get("img") or c.get("image") or "").rsplit("/", 1)[-1] or (c.get("name") or "")[:24]


def hold(fresh, cached_keys):
    """前に選んだ商品を同じ順で出す。価格などは今日取り直した値。買えなくなった商品の分だけ、新しい商品で埋める（空白は作らない）。"""
    by = {ikey(c): c for c in fresh}
    out = [by[k] for k in cached_keys if k in by]
    used = {ikey(c) for c in out}
    out += [c for c in fresh if ikey(c) not in used][: max(0, len(fresh) - len(out))]
    return out[: len(fresh)] if len(fresh) else out


def stabilize(rank5, gen, ys):
    """入れ替えの日（火・土）以外は、前回の商品の顔ぶれを保つ。初回・入れ替えの日は、今日の選びを記録する。"""
    slot = hub_slot()
    try:
        c = json.loads(HUB_CACHE.read_text(encoding="utf-8")) if HUB_CACHE.exists() else {}
    except Exception:
        c = {}
    cur = {"key": slot, "rank5": [ikey(x) for x in rank5], "gen": {k: [ikey(x) for x in v] for k, v in gen.items()},
           "ys": [[ikey(x) for x in it] for (_l, _t, _u, it) in ys]}
    if c.get("key") != slot or not c.get("gen"):
        HUB_CACHE.write_text(json.dumps(cur, ensure_ascii=False), encoding="utf-8")
        print("   ファッションのジャンル：入れ替えの日（今日の選びを記録）")
        return rank5, gen, ys
    rank5 = hold(rank5, c.get("rank5", []))
    for k in list(gen):
        if c["gen"].get(k):
            gen[k] = hold(gen[k], c["gen"][k])
    ys2 = []
    for i, (l, t, u, it) in enumerate(ys):
        ck = (c.get("ys") or [])
        ys2.append((l, t, u, hold(it, ck[i]) if i < len(ck) and ck[i] else it))
    print("   ファッションのジャンル：前回の顔ぶれを保って価格だけ新しく")
    return rank5, gen, ys2



def main():
    cfg = load_config(Path(os.environ.get("CONFIG_BASE") or BASE))
    if not cfg:
        sys.exit("設定が読めません")
    api = Rakuten(cfg)
    p = SITE / "fashion" / "index.html"
    if not p.exists():
        sys.exit("fashion/index.html がありません")
    rank5 = ranking(api)
    gen = {}
    t = p.read_text(encoding="utf-8")
    yh = None
    ys = yahoo_store_sections(cfg)
    seen = set()   # 上の段（お店ごと）に出した商品は、ジャンルの欄に重ねて出さない
    for _l, _t, _u, its_ in ys:
        for c in its_:
            seen |= pkeys(c)
    for lab, slug, kw, lab2 in []:   # 服のジャンルは zozo_genres に統一（2026-12-20）
        gen[slug] = genre_items(api, kw, lab2, GENRE_N, seen)
    gen.update(zozo_genres(cfg, seen=seen))
    loco = locondo_block(cfg, locondo_items(api))
    if not loco:   # 取れなかった朝は、前の段をそのまま残す
        m = re.search(r"<h2 id=locondo>.*?(?=<!--/fhub-->)", t, re.S)
        loco = m.group(0) if m else ""
    if loco and "href='#locondo'" not in t:
        t = t.replace("<a href='#fashion'>楽天ファッション</a>", "<a href='#locondo'>ロコンド</a><a href='#fashion'>楽天ファッション</a>", 1)
    t = t.replace("<a href='#zrank'>売れ筋ランキング</a>", "")   # 公式ランキングの段を外したので、行き先も外す
    t = t.replace("<a href='#zozo'>ZOZOTOWN</a>", "")
    if "<a href='#genres'>ジャンル別</a>" in t and "<a href='#ranking'>人気ランキング</a>" in t:   # 目次：人気ランキング→ジャンル別→お店
        t = t.replace("<a href='#genres'>ジャンル別</a>", "", 1).replace("<a href='#ranking'>人気ランキング</a>", "<a href='#ranking'>人気ランキング</a><a href='#genres'>ジャンル別</a>", 1)
    rank5, gen, ys = stabilize(rank5, gen, ys)
    blk, blk2 = build_hub(rank5, gen, yh, cfg, ys, loco)
    if "<!--fhub-->" in t:
        t = re.sub(r"<!--fhub-->.*?<!--/fhub-->", lambda m: blk, t, 1, re.S)
    if "<!--fhub2-->" in t:
        t = re.sub(r"<!--fhub2-->.*?<!--/fhub2-->", lambda m: blk2, t, 1, re.S)
    p.write_text(t, encoding="utf-8")
    for _ in (1, 2):   # 2回目で、どのページにもすべてのジャンルへの行き先がそろう
        for lab, slug, src in all_genres():
            if len(gen.get(slug) or []) >= 6:   # 取れなかったジャンルは、前の日のページを残す
                build_genre_page(t, lab, slug, gen[slug], src)
    print("ランキング", len(rank5), "／", {s: len(v) for s, v in gen.items()})


if __name__ == "__main__":
    main()

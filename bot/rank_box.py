"""比較記事に「今日の楽天ランキング（上位5）」の段を入れ、更新のたびに入れ替える。
（2026-11-29 坂田さん「サイト流入増やし」。検索で「楽天 加湿器 ランキング」などで表示されているため、その日の順位を載せる）
使い方: python bot/rank_box.py   （環境変数 SITE_DIR・CONFIG_BASE は bf_article.py と同じ。bf_article.py からも毎朝呼ぶ）"""
import html, os, re, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from rakuten import Rakuten, load_config  # noqa: E402
from run_daily import short_name          # noqa: E402

SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
esc = html.escape
N = 5
TOP = 5   # 5位まで載せ、まとめと一番上の上位3つを付ける（2026-12-07 坂田さん「ランキングは5位まで」。以前は10位）
# 記事名：(楽天のジャンルID, 見出しの言葉, 外す商品)
PAGES = {
    "microwave-vs-oven-range": (502695, "オーブンレンジ", r"皿|ターンテーブル単品|ラップ|カバー|ミトン|ふるさと|部品|中古"),
    "circulator-vs-fan": (409927, "サーキュレーター", r"替えフィルター|リモコン単品|羽根のみ|カバーのみ"),
    "humidifier": (204549, "加湿器", r"交換用|用フィルター|フィルターカートリッジ|アロマオイル|洗浄剤|クエン酸|温湿度計|精製水|詰め?替え?用"),
    "osechi": (410890, "おせち", r"重箱|お重のみ|祝箸"),
    "kani": (110411, "カニ", r"かにみそ缶|カニカマ|かまぼこ"),
    "shinmai": (201184, "お米", r"米びつ|米袋"),
    "protein": (567617, "プロテイン", r"シェイカー|プロテインバー|クッキー"),
    "hair-oil": (568579, "ヘアオイル", r"空容器|詰め替えボトル"),
    "electric-blanket": (208397, "電気毛布", r"カバーのみ|収納袋"),
    "wearable-blanket": (567532, "着る毛布", r"子供用のみ|ペット用"),
    "electric-shaver": (208532, "電気シェーバー", r"替刃|替え刃|洗浄液|カートリッジ"),
    "hair-dryer": (502792, "ドライヤー", r"スタンド|ホルダー|ノズル単品"),
    "cleansing-oil": (405061, "クレンジングオイル", r"空容器|ポンプのみ"),
    "pet-sheet": (409755, "ペットシーツ", r"トレー|トレイ本体"),
    "toilet-paper-bulk": (501098, "トイレットペーパー", r"ホルダー|カバー"),
    "toothpaste": (204759, "歯磨き粉", r"ホワイトニング ?シート|テープ|歯ブラシ単品"),
    "washer-stand": (211876, "洗濯機かさ上げ台", r"乾太|防水パン|乾燥機専用"),
    "water-filter-cartridge": (212491, "浄水器・カートリッジ", r"互換|対応 ?浄水|ビルトイン|水栓"),
    "basketball-shoes": (214621, "バスケットシューズ", r"インソール|靴ひも|シューレース|シューズケース"),
    "dishwasher-detergent": (216012, "食洗機用洗剤", r"業務用|庫内|クリーナー|ラック|食洗機本体|リンス|仕上剤|洗濯"),
    "tv-makers": (563843, "55型テレビ", r"リモコン|スタンド|壁掛け|フィルム|テレビ台|中古"),
    "down-jackets": (558873, "メンズ ダウンジャケット", r"レディース(?!.*メンズ)|キッズ|並行輸入|中古|フェイクダウン|プリマロフト|PRIMALOFT|中綿"),
    "ladies-down-jackets": (555087, "レディース ダウン", r"メンズ(?!.*レディース)|キッズ|並行輸入|中古|フェイクダウン|中綿"),
    "ladies-nakawata-outer": (555087, "レディース 中綿アウター", r"メンズ(?!.*レディース)|キッズ|並行輸入|中古"),
    "ladies-sneakers": (206906, "レディース スニーカー", r"靴ひも|インソール|キッズ|並行輸入|中古|ミュール|ブーツ|サンダル"),
    "christmas-cake": (410951, "クリスマスケーキ", r"業務用|オーナメント単品|型抜き"),
    "drum-washer": (550648, "ドラム式洗濯機", r"中古|アウトレット|防振|マット|ゴム|かさ上げ|カバー|ポータブル"),
    "toilet-cleaning": (216022, "トイレ掃除用品", r"業務用|互換|アラウーノ|小便器|補充液"),
}
MUST = {"humidifier": r"加湿", "electric-blanket": r"電気.{0,6}(毛布|ブランケット)|電熱", "wearable-blanket": r"着る毛布", "electric-shaver": r"シェーバー|髭剃り",
        "hair-dryer": r"ドライヤー", "cleansing-oil": r"クレンジング.{0,12}オイル", "pet-sheet": r"ペットシー|トイレシー", "toilet-paper-bulk": r"トイレット",
        "toothpaste": r"歯磨き|歯みがき|ハミガキ", "washer-stand": r"かさ上げ|かさあげ|洗濯機.{0,6}台", "water-filter-cartridge": r"浄水|カートリッジ",
        "basketball-shoes": r"バスケ|バッシュ", "shinmai": r"新米|令和8年産",
        "dishwasher-detergent": r"食洗機|食器洗い乾燥機|食器洗い機", "tv-makers": r"55\s?(型|V|インチ)", "down-jackets": r"ダウン", "ladies-down-jackets": r"ダウン",
        "ladies-nakawata-outer": r"中綿", "ladies-sneakers": r"スニーカー", "christmas-cake": r"クリスマス", "drum-washer": r"ドラム", "toilet-cleaning": r"トイレ"}
MIN_PRICE = {"drum-washer": 60000}   # 本体だけを残す
# 服と靴の人気ブランドは、公式か大手の店だけ
RISKY_BY = {"down-jackets": r"NORTH ?FACE|ノース ?・?フェイス|モンクレール|MONCLER|水沢|カナダグース",
            "ladies-down-jackets": r"NORTH ?FACE|ノース ?・?フェイス|モンクレール|MONCLER|水沢|カナダグース",
            "ladies-sneakers": r"adidas|アディダス|New ?Balance|ニューバランス|NIKE|ナイキ"}
# 偽物が出やすいブランドは、公式か大手の店だけ
RISKY = r"ReFa|リファ|ダイソン|Dyson|シュウ ?ウエムラ|shu ?uemura|アルティム8"
TRUSTED = r"MTG|公式|楽天ビック|ビックカメラ|ヤマダ|コジマ|ケーズ|エディオン|Joshin|ジョーシン|Rakuten Fashion|adidas Online|SuperSports|ABC|アルペン|ゼビオ|ヒマラヤ"


# 同じ商品が店ちがいで何度も並ばないようにする呼び名
ALIAS = [r"LOA|ロア ?ザ", r"Brilliant|ブリリアント ?モア", r"エクスプロージョン", r"ビーレジェンド", r"GLIDE ?NOVA|グライド ?ノヴァ", r"スキンクリア", r"オルビス ?ザ ?クレンジング",
         r"チェックアップ ?スタンダード|Check-?Up ?Standard", r"track ?(oil|トラック)|トラックオイル", r"ポリッシュオイル", r"マイルドクレンジング ?オイル", r"VITAS"]


def same_item(a, b):
    if any(re.search(r, a, re.I) and re.search(r, b, re.I) for r in ALIAS):
        return True
    g = lambda s: {s[i:i + 2] for i in range(len(s) - 1)}
    x, y = g(re.sub(r"\W", "", a.lower())), g(re.sub(r"\W", "", b.lower()))
    return len(x & y) / max(len(x | y), 1) > 0.55


def pick(ranked, slug, ng, n):
    out = []
    for x in sorted(ranked, key=lambda x: x["rank"]):
        if usable(x, slug, ng) and not any(same_item(x["name"], y["name"]) for y in out):
            out.append(x)
    return out[:n]


def usable(x, slug, ng):
    n, shop = x["name"], x.get("shop", "")
    if not x.get("image") or not x["review_count"] or re.search(ng, n) or (slug in MUST and not re.search(MUST[slug], n, re.I)):
        return False
    if "LOHACO" in shop.upper() or "ふるさと納税" in n:
        return False
    if slug == "shinmai" and re.search(r"令和7年産", n):
        return False
    if x["price"] < MIN_PRICE.get(slug, 0):
        return False
    if slug in RISKY_BY and re.search(RISKY_BY[slug], n, re.I) and not re.search(TRUSTED, shop):
        return False
    return not (re.search(RISKY, n, re.I) and not re.search(TRUSTED, shop))


CSS = ("<style>.rkb{list-style:none;padding:0;margin:10px 0;display:grid;gap:8px}"
       ".rkb a{display:grid;grid-template-columns:46px 76px 1fr;gap:10px;align-items:center;text-decoration:none;color:inherit;"
       "border:1px solid var(--line,#e6dfd5);border-radius:12px;padding:8px 10px;background:var(--card,#fff)}"
       ".rkb b.no{font-size:16px;text-align:center;white-space:nowrap}.rkb img{width:76px;height:76px;object-fit:contain;background:#fff;border-radius:8px}"
       ".rkb span{min-width:0;font-size:13px;line-height:1.5}.rkb strong{display:block;font-size:14px}.rkb em{font-style:normal;color:#bf0000;font-weight:bold;font-size:15px}</style>")


def clean(name):
    s = re.sub(r"≪[^≫]*≫|《[^》]*》|「[^」]*(?:OFF|円|倍|位|まで)[^」]*」|「\s*」", " ", name)
    s = short_name(s, 400)
    s = " ".join(w for w in s.split() if not re.search(r"円|以上確定|値上げ|タダ|お得|1位|受賞", w))
    s = re.sub(r"^[!！?？、。・/／|｜:：)）\]\s]+", "", s)
    s = s or short_name(name, 400)
    return s if len(s) <= 42 else s[:41] + "…"


def mist(name):
    """加湿の方式（商品名の表記だけで判定。書いていないものは空）。"""
    if "ハイブリッド" in name:
        return "ハイブリッド式"
    for k, v in (("気化", "気化式"), ("スチーム", "スチーム式"), ("加熱式", "スチーム式"), ("超音波", "超音波式")):
        if k in name:
            return v
    return ""


def summary(items):
    """上位の中身を数字でまとめる（毎朝の順位から計算する）。"""
    ps = [x["price"] for x in items]
    many = max(items, key=lambda x: x["review_count"])
    out = [f"価格は<b>¥{min(ps):,}〜¥{max(ps):,}</b>",
           f"レビューがいちばん多いのは<b>{esc(clean(many['name']))}</b>（{many['rank']}位・{many['review_count']:,}件・★{many['review_avg']}）"]
    rated = [x for x in items if x["review_count"] >= 100]
    if rated:
        hi = max(rated, key=lambda x: (x["review_avg"], x["review_count"]))
        out.append(f"レビュー100件以上で★がいちばん高いのは<b>{esc(clean(hi['name']))}</b>（{hi['rank']}位・★{hi['review_avg']}）")
    kinds = {}
    for x in items:
        k = mist(x["name"])
        if k:
            kinds[k] = kinds.get(k, 0) + 1
    if kinds:
        out.append("方式（商品名の表記）は" + "・".join(f"{k}{v}点" for k, v in sorted(kinds.items(), key=lambda a: -a[1])))
    return "<ul>" + "".join(f"<li>{o}</li>" for o in out) + "</ul>"


def box(items, word, now, slug=""):
    day = f"{now.month}/{now.day}"
    rows = ""
    for it in items:
        nm = clean(it["name"])
        img = re.sub(r"_ex=\d+x\d+", "_ex=300x300", it["image"])   # 76ドットで表示するので軽い画像
        rv = f"レビュー{it['review_count']:,}件 ★{it['review_avg']}" if it["review_count"] else "レビューはまだありません"
        rows += (f"<li><a class=rk href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank><b class=no>{it['rank']}位</b>"
                 f"<img class=rkimg src='{esc(img)}' alt='{esc(nm)}' width=76 height=76 loading=lazy>"
                 f"<span><strong>{esc(nm)}</strong><em>¥{it['price']:,}</em>　{rv}"
                 + (f"<br>{mist(it['name'])}" if slug == "humidifier" and mist(it["name"]) else "") + "</span></a></li>")
    return (f"<!--rank-->{CSS}<h2 id=rank>今日の楽天 {word}ランキング（{day}時点）</h2>"
            f"<p class=note>楽天市場の{word}ジャンルのランキングから{len(items)}件を、順位の高い順に載せています（順位の数字は楽天のまま。毎朝更新。付属品・別の種類の商品・レビューのない商品は除くため、順位が飛ぶことがあります）。"
            "価格・順位・レビューは取得した時点のものです。タップすると楽天市場の商品ページが開きます。</p>"
            + summary(items)
            + f"<ol class=rkb>{rows}</ol><!--/rank-->")


def top3(items, word, now):
    """ページの一番上に置く、今日の1〜3位（検索した人への答えを先に出す）。"""
    # 見られても押されない（ドラム式は表示10・ボタン0）ので、一番上の3つにそのまま買えるボタンを付ける（2026-12-16 坂田さん「クリックした人を買わせる」）
    li = "".join(f"<li style='margin:0 0 8px'><b>{it['rank']}位</b>　{esc(clean(it['name']))}<br>¥{it['price']:,}・★{it['review_avg']}（{it['review_count']:,}件）"
                 f"<br><a href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank style='display:inline-block;margin-top:4px;padding:7px 14px;border-radius:999px;background:#bf0000;color:#fff!important;font-weight:700;text-decoration:none;font-size:13px'>楽天で見る ›</a></li>" for it in items[:3])
    return (f"<!--ranktop--><div style='border:1px solid var(--line,#e6dfd5);border-radius:12px;background:var(--card,#fff);padding:10px 14px;margin:10px 0;font-size:14px;line-height:1.7;overflow-wrap:anywhere'>"
            f"<p style='margin:0;font-weight:900;font-size:16px'>今日の楽天 {word}ランキングの上のほう3つ（{now.month}/{now.day}）</p>"
            f"<ul style='list-style:none;padding:0;margin:6px 0'>{li}</ul>"
            f"<div style='font-size:13px;line-height:1.7'>{summary(items)}</div></div><!--/ranktop-->")


# 自動投入の洗剤・柔軟剤：楽天の商品検索から、商品名に「自動投入」とあるものをレビュー件数の多い順に（2026-12-04）
AUTO_NG = r"洗濯機\s*\d|全自動|乾燥機能|掃除機|業務用|法人|18kg|タンク|パッキン|正規輸入|部品|パーツ"
AUTO_BRANDS = (("ハミング", "ハミング"), ("ラ ?コルベイユ", "ラコルベイユ"), ("レノア", "レノア"), ("ソフラン", "ソフラン"), ("NANOX|ナノックス", "NANOX"),
               ("アリエール", "アリエール"), ("アタック", "アタック"), ("bH", "bH"), ("ボールド", "ボールド"), ("さらさ", "さらさ"), ("ファーファ", "ファーファ"), ("ダウニー|Downy", "ダウニー"))
AUTO_Q = {"柔軟剤": ("自動投入 柔軟剤", "柔軟剤 自動投入専用", "レノア 自動投入 柔軟剤", "ソフラン 自動投入 柔軟剤"),
          "洗剤": ("自動投入 洗剤", "洗濯洗剤 自動投入専用", "アタック 自動投入 洗剤", "アリエール 自動投入 洗剤")}


def auto_items(api, kind):
    found = {}
    for q in AUTO_Q[kind]:
        for x in api.search_cheapest(q, hits=30, sort="-reviewCount", max_price=7000):
            n = x["name"]
            if "自動投入" not in n or re.search(AUTO_NG, n) or "LOHACO" in x["shop"].upper() or not x["review_count"] or not x.get("image"):
                continue
            soft = "柔軟剤" in n and not re.search(r"洗濯洗剤|柔軟剤入り|柔軟剤配合", n)
            if (kind == "柔軟剤") != soft or (kind == "洗剤" and "洗剤" not in n):
                continue
            b = next((v for k, v in AUTO_BRANDS if re.search(k, n, re.I)), None)
            if b and kind == "柔軟剤":   # 柔軟剤は商品が少ないので、香り違いは別の商品として数える
                b += "".join(k for k in ("ローズ", "グリーン") if k in n)[:3]
            if b and (b not in found or x["review_count"] > found[b]["review_count"]):
                found[b] = x
        time.sleep(1.1)
    top = sorted(found.values(), key=lambda x: -x["review_count"])[:5]
    return [{**x, "rank": i} for i, x in enumerate(top, 1)]


def auto_box(api, now):
    day, parts = f"{now.month}/{now.day}", ""
    for kind in ("柔軟剤", "洗剤"):
        items = auto_items(api, kind)
        if len(items) < 2:
            return None
        b = box(items, "", now)
        rows = b[b.index("<ol class=rkb>"):b.index("</ol>") + 5]
        parts += f"<h2 id=rank-{'soft' if kind == '柔軟剤' else 'det'}>自動投入の{kind}ランキング（楽天のレビュー件数順・{day}）</h2>{rows}"
    return (f"<!--rank-->{CSS}{parts}<p class=note>楽天市場で、商品名に「自動投入」とある洗濯用の商品を、レビュー件数が多い順に並べています（ブランドごとに1つ。セット数はそれぞれ違います）。"
            "価格・レビューは取得した時点のもので、毎朝更新します。お使いの洗濯機で使えるかは、取扱説明書と商品ページで確認してください。</p><!--/rank-->")


def drop_rank(p):
    """下のランキング段と、目次・案内リンクを外す（上の3つに1本化。何度回しても同じ）。"""
    t = p.read_text(encoding="utf-8")
    t2 = re.sub(r"<!--rank-->.*?<!--/rank-->", "", t, count=1, flags=re.S)
    t2 = re.sub(r"<li><a href='#rank'>[^<]*</a></li>", "", t2)
    t2 = re.sub(r"<a href='#rank'>続きを見る ↓</a>", "", t2)
    if t2 != t:
        p.write_text(t2, encoding="utf-8")


def put(p, new):
    """段を入れ替える。はじめて入れる場所は「よくある質問」の前。"""
    t = p.read_text(encoding="utf-8")
    if "<!--rank-->" in t:
        t2 = re.sub(r"<!--rank-->.*?<!--/rank-->", lambda _: new, t, count=1, flags=re.S)
    else:
        m = re.search(r"<h2[^>]*>よくある質問</h2>", t)
        m = m or re.search(r"<h2[^>]*>関連する記事</h2>", t)
        if not m:
            print("入れる場所がありません", p.name); return False
        t2 = t[:m.start()] + new + t[m.start():]
    t2 = re.sub(r"(<a href='#rank-(?:soft|det)'>[^<]*?)・\d+/\d+）", r"\1）", t2)   # 目次に日付を残さない（古くなる）
    if t2 != t:
        p.write_text(t2, encoding="utf-8")
    return True


def apply(api, now=None):
    now = now or datetime.now(timezone(timedelta(hours=9)))
    done = []
    for slug, (genre, word, ng) in PAGES.items():
        p = SITE / "articles" / f"{slug}.html"
        if not p.exists():
            continue
        try:
            ranked = []
            for page in (1, 2, 3, 4):   # 別の種類の商品が混ざるジャンルは、下の順位まで見る
                try:
                    ranked += api.ranking(genre, page=page) or []
                except Exception:
                    if page == 1:
                        raise
                    break   # 下の順位が無いジャンルは、あるところまで
                items = pick(ranked, slug, ng, TOP)
                if len(items) >= TOP:
                    break
                time.sleep(1.1)
        except Exception as e:
            print("ランキング失敗", slug, str(e)[:60]); continue
        time.sleep(1.1)
        if len(items) < N:
            print("商品が少ないので入れません", slug, len(items)); continue
        drop_rank(p)   # 下の同じランキングは置かない（上の3つに1本化）
        t = p.read_text(encoding="utf-8")
        tp = top3(items, word, now)
        if "<!--ranktop-->" in t:
            t = re.sub(r"<!--ranktop-->.*?<!--/ranktop-->", lambda _: tp, t, count=1, flags=re.S)
        elif "<!--/upd-->" in t:
            t = t.replace("<!--/upd-->", "<!--/upd-->" + tp, 1)
        else:
            t = t.replace("</h1>", "</h1>" + tp, 1)
        p.write_text(t, encoding="utf-8")
        done.append(slug)
    p = SITE / "articles" / "laundry-auto-dosing.html"
    if p.exists():
        try:
            b = auto_box(api, now)
            if b and put(p, b):
                t = p.read_text(encoding="utf-8")
                tp = ("<!--ranktop--><p style='border:1px solid var(--line,#e6dfd5);border-radius:12px;background:var(--card,#fff);padding:10px 14px;margin:10px 0;font-size:15px;line-height:2'>"
                      f"<b>楽天のレビュー件数順（{now.month}/{now.day}）</b><br><a href='#rank-soft'>自動投入の柔軟剤ランキング ↓</a><br><a href='#rank-det'>自動投入の洗剤ランキング ↓</a></p><!--/ranktop-->")
                if "<!--ranktop-->" in t:
                    t = re.sub(r"<!--ranktop-->.*?<!--/ranktop-->", lambda _: tp, t, count=1, flags=re.S)
                elif "<!--/upd-->" in t:
                    t = t.replace("<!--/upd-->", "<!--/upd-->" + tp, 1)
                p.write_text(t, encoding="utf-8")
                done.append("laundry-auto-dosing")
        except Exception as e:
            print("自動投入の段に失敗", str(e)[:60])
    print(f"楽天ランキングの段を更新：{len(done)}本 {done}")
    return done


if __name__ == "__main__":
    cfg = load_config(Path(os.environ.get("CONFIG_BASE") or BASE))
    if not cfg:
        sys.exit("設定が読めません")
    apply(Rakuten(cfg))

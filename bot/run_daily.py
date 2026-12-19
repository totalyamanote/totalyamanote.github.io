"""毎朝1回実行する。

① ランキング速報：前日との差分（初ランクイン／急上昇／ポイント高倍率）から X/Threads 用の投稿案を作る
③ 最安値ウォッチ：watchlist の実質最安値（価格−ポイント）を記録し、静的HTMLページを生成する

使い方:
  python3 run_daily.py --mock   # キー無しで動作確認
  python3 run_daily.py          # 本番（config.json にキーを入れてから）
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.parse
import zlib
from datetime import datetime, timedelta
from pathlib import Path

from rakuten import SEARCH_URL, Rakuten, big_image, load_config
from select_posts import build_queue
from hub import apply_hub

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DATA_DIR") or BASE / "data").resolve()
OUT = Path(os.environ.get("OUT_DIR") or BASE / "out").resolve()
SITE = Path(os.environ.get("SITE_DIR") or BASE / "site").resolve()
HISTORY_DAYS = 90
MIN_PRICE = 3000   # 安っぽい商品は出さない（2026-12-09 持ち主「あんまりチープすぎる商品はやめて」）
MIN_REV = 1000     # 掲載する商品はレビュー1,000件以上・売れ筋（レビューの多い順）（2026-12-09 持ち主）
MAX_PRICE = 999999999   # 上限なし（2026-11-25 坂田さん「9,800円のリミット外す」。売れたのは2.9万〜5.9万円の商品）。下限は MIN_PRICE
FURUSATO_MAX = 9999
# 今どき使う人が少ない・紹介しても響かない商品は出さない（2026-09-28 ユーザー指定「プリンターのインクなど不要」）
OLD_NG = re.compile(r"水筒|タンブラー|マグボトル|灰皿|コスチューム|仮装|衣装(?!ケース|収納|ボックス|BOX)|コスプレ|タバコ|煙草|たばこ|アイコス|IQOS|iQOS|シケモク|VAPE|ベイプ|ニコチン|互換機|インク|トナー|プリンタ|カートリッジ|リボン|FAX|ファックス|感熱紙|フロッピー|CD-R|DVD-R|ブルーレイディスク|BD-R|(?<![A-Za-z])MD(?![A-Za-z])|カセットテープ|VHS|ビデオテープ|電話機|ワープロ|ラミネートフィルム|不織布|(?<!フェイス)(?<!シート)(?<!美容)(?<!ヘア)(?<!アイ)(?<!スリープ)マスク(?!パック)")   # マスクも不要（2026-09-28 ユーザー指定）。灰皿・コスチューム/仮装/衣装も不要（2026-11-23 坂田さん）
HOTEL_MAX = 20000   # ホテルは1人2万円以内（2026-10-16 ユーザー指定）
# 電気を使う商品は載せない（2026-10-16 ユーザー指定「Githubの商品は電機使う系はいらない」）
ELEC_NG = re.compile(r"家電|電気|電動|充電|電池|バッテリー|USB|イヤホン|ヘッドホン|スピーカー|ドライヤー|ヘアアイロン|ヒーター|加湿器|除湿機|空気清浄|扇風機|サーキュレーター|ケトル|炊飯器|電子レンジ|トースター|掃除機|シェーバー|美顔器|マッサージ器|LED|デスクライト|マウス(?!ウォッシュ|ピース)|キーボード|ケーブル|充電器|Bluetooth|ワイヤレス")


def bf_active():
    """ブラックフライデー期間か（site/bot/data/sale_event.json の最初の開始日の3日前〜最後の終了日）。この間は「ポイント倍率が高い商品」を増やす（2026-11-22 坂田さん）。"""
    try:
        import datetime as _dt
        for base in (Path(__file__).resolve().parent / "data", Path(__file__).resolve().parent / "bot" / "data", Path(__file__).resolve().parent / "site" / "bot" / "data"):
            f = base / "sale_event.json"
            if f.exists():
                ms = json.loads(f.read_text(encoding="utf-8"))["malls"]
                st = min(m["start"] for m in ms if m.get("start"))
                en = max(m["end"] for m in ms if m.get("end"))
                today = _dt.date.today()
                return _dt.date.fromisoformat(st[:10]) - _dt.timedelta(days=3) <= today <= _dt.date.fromisoformat(en[:10])
    except Exception as e:  # noqa: BLE001
        print("BF期間の判定に失敗（通常表示）", e)
    return False


BF_ON = bf_active()
STEP = "毎日" if BF_ON else "3日ごと"   # 入れ替えの周期。ブラックフライデー中は毎日（2026-11-24 坂田さん）


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def short_name(name, limit=38):
    # 楽天の商品名は【】や送料無料などの宣伝文句が長いので落とす
    s = re.sub(r"【[^】]*】|\[[^\]]*\]|＼[^／]*／|★|☆|◆|♪", " ", name)
    s = re.sub(r"(送料無料|ポイント\d+倍|楽天\d+位|あす楽|クーポン\S*|P\d+倍)", " ", s)
    # 日付は商品名ではない（2026-11-19 坂田さん「日付不要」）：11/14・11/14〜11/17・11月14日・(11/14)
    s = re.sub(r"[（(]?\d{1,2}/\d{1,2}[）)]?(\s*[〜～~\-－]\s*[（(]?\d{1,2}/\d{1,2}[）)]?)?|\d{1,2}月\d{1,2}日(\s*[〜～~]\s*\d{1,2}月?\d{1,2}日)?", " ", s)
    # 宣伝の語（期限・倍率・割引・限定など）を含む語は落とす（商品名だけ残す）
    s = " ".join(w for w in s.split() if not re.search(r"マデ|まで|迄|限定|OFF|off|%|％|倍|クーポン|セール|SALE|送料|ランキング|位|受賞|獲得|特典|お買い物マラソン|\d+日|\d+:\d+|^[+＋]", w))
    s = re.sub(r"\s+", " ", s).strip()
    if not s:  # 全部落ちたら元の名前を使う
        s = re.sub(r"\s+", " ", name).strip()
    return s if len(s) <= limit else s[:limit - 1] + "…"


def x_weight(text):
    """Xの文字数（全角=2, 半角=1, URL=23）。上限280。"""
    urls = re.findall(r"https?://\S+", text)
    rest = re.sub(r"https?://\S+", "", text)
    return sum(1 if ord(c) < 0x1100 else 2 for c in rest) + 23 * len(urls)


# ---------------- ① ランキング速報 ----------------
def ranking_digest(api, cfg, today):
    rules = cfg["ranking_rules"]
    posts = []
    for g in cfg["ranking_genres"]:
        snap_path = DATA / f"ranking_{g['genre_id']}.json"
        prev = load_json(snap_path, {})
        prev_rank = {x["item_code"]: x["rank"] for x in prev.get("items", [])}
        try:
            items = api.ranking(g["genre_id"])
        except RuntimeError as e:
            print(f"   ⚠ {g['name']} のランキング取得に失敗: {e}", file=sys.stderr)
            continue
        first_run = not prev_rank

        for it in items:
            code, rank = it["item_code"], it["rank"]
            reasons = []
            if not first_run and code not in prev_rank and rank <= 30:
                reasons.append(f"🆕 {g['name']}ランキング初登場{rank}位")
            elif code in prev_rank and prev_rank[code] - rank >= rules["jump_threshold"]:
                reasons.append(f"📈 {g['name']}で{prev_rank[code]}位→{rank}位に急上昇")
            if it["point_rate"] >= rules["high_point_rate"]:
                reasons.append(f"💰 ポイント{it['point_rate']}倍")
            if first_run and rank <= 3:
                reasons.append(f"👑 {g['name']}ランキング{rank}位")
            if reasons and MIN_PRICE <= it["price"] <= MAX_PRICE and not OLD_NG.search(short_name(it["name"], 80)):
                posts.append({"genre": g["name"], "reasons": reasons, **it})

        save_json(snap_path, {"date": today, "items": items})

    # 急上昇・初登場 > ポイント、の順で上位だけ
    posts.sort(key=lambda p: (not any(r[0] in "🆕📈👑" for r in p["reasons"]), p["rank"]))
    return posts[: rules["max_posts"]]


def _review_phrase(n):
    if n >= 10000:
        return f"レビュー{n/10000:.1f}万件".replace(".0万", "万")
    if n >= 1000:
        return f"レビュー{n:,}件"
    return ""


def _hook(p):
    """事実（順位・ポイント・レビュー数）から書き出しを作る。使用体験の捏造はしない。
    どの型を使ったかを p["hook_id"] に残し、learning.py で成果と突き合わせる。"""
    text = _hook_text(p)
    return text


def _hook_text(p):
    r = " ".join(p["reasons"])
    rv = _review_phrase(p["review_count"])
    kind = short_name(p["name"], 18)
    pick = (zlib.crc32(p["item_code"].encode()) + p.get("_variant", 0)) % 3
    p["hook_id"] = f"jump{pick}"
    if "急上昇" in r:
        m = re.search(r"(\d+)位→(\d+)位", r)
        return [f"昨日{m.group(1)}位だったのに今日{m.group(2)}位まで来てる📈 何かあった？",
                f"{kind}、1日で{m.group(1)}位→{m.group(2)}位。急に売れ始めてて気になる",
                f"ランキング見てたら{m.group(2)}位に急浮上してるのがあった👀"][pick]
    if "初登場" in r:
        p["hook_id"] = f"new{pick}"
        m = re.search(r"初登場(\d+)位", r)
        return [f"今日いきなり{p['genre']}ランキング{m.group(1)}位に入ってきたやつ",
                f"見慣れないのが{m.group(1)}位に初登場してた👀",
                f"{p['genre']}ランキング、新顔が{m.group(1)}位に"][pick]
    if "ランキング" in r and "位" in r:
        p["hook_id"] = f"rank{pick}"
        m = re.search(r"ランキング(\d+)位", r)
        return [f"{p['genre']}で今{m.group(1)}位のやつ、{rv or '評価' }{'もすごい' if rv else '高め'}",
                f"{p['genre']}ランキング{m.group(1)}位。{rv + 'は強い' if rv else '売れてる'}",
                f"今{p['genre']}で一番売れてる系のやつ（{m.group(1)}位）"][pick]
    pt = re.search(r"ポイント(\d+)倍", r)
    if pt:
        p["hook_id"] = f"point{pick}"
        base = f"{rv}の" if rv else ""
        return [f"{base}{kind}が今ポイント{pt.group(1)}倍になってた👀",
                f"ポイント{pt.group(1)}倍きてる。{rv + 'の定番' if rv else '買う予定あった人向け'}",
                f"これポイント{pt.group(1)}倍なの地味にありがたい"][pick]
    return f"{kind}、気になってる人向けにメモ"


def _comment(p):
    price = p["price"]
    pick = (zlib.crc32((p["item_code"] + "c").encode()) + p.get("_variant", 0)) % 3
    if p["point_rate"] >= 5:
        soon = False
        if p.get("point_end"):
            try:
                soon = (datetime.strptime(p["point_end"][:16], "%Y-%m-%d %H:%M") - datetime.now()).days < 7
            except ValueError:
                pass
        consumable = p.get("genre") in ("日用消耗品", "美容・コスメ", "ダイエット・健康")
        last = ("倍率はすぐ戻ることが多いので、買う予定だった人は今のうちかも。" if soon
                else "消耗品なら、倍率が高いうちにストックしておくのもあり。" if consumable
                else "買い替えを考えてた人は、倍率が高いうちにチェックを。")
        return ["消耗品や買い替え予定のものは、ポイント高い日にまとめるのが一番おトク。",
                "楽天カード払いやお買い物マラソンの買いまわりで、ポイントはさらに上乗せできます。",
                last][pick]
    if p["review_count"] >= 1000:
        return ["これだけレビューが集まってると、ハズレにくいのはありがたい。",
                "迷ったときは結局こういう定番に落ち着く。",
                "レビューを読んでから決めたい派なので、件数が多いのは助かる。"][pick]
    return ["気になった人はレビューだけでも見てみて。",
            "まだレビューは少なめなので、買うなら詳細を要チェック。",
            "価格は変わりやすいので、気になる人は早めに確認を。"][pick]


def compose_post(p, stamp):
    """事実＋ひとこと＋締め切り＋ハッシュタグ。自分で使った体験は書かない。
    広告表示は最後の行に単独で「【PR】」（2026-09-25 ユーザー指定。ハッシュタグとは別の行＝ステマ規制で埋もれさせない）。"""
    short_stamp = datetime.strptime(stamp, "%Y/%m/%d %H:%M").strftime("%-m/%-d %H:%M")
    deadline = ""
    if p.get("point_end") and p["point_rate"] >= 2:
        try:
            end = datetime.strptime(p["point_end"][:16], "%Y-%m-%d %H:%M")
            deadline = f"⏰ポイント{p['point_rate']}倍は{end.month}/{end.day} {end:%H:%M}まで"
        except ValueError:
            pass
    ship = " 送料無料" if p.get("postage_free") else ""
    tags = f"#楽天 {GENRE_TAGS.get(p.get('genre'), '#楽天市場')}"
    # うちの強み＝実質価格（価格−ポイント）。価格・ポイント・実質価格を必ず書き、実質価格をいちばん目立たせる（2026-09-25 ユーザー指定）
    rate = p.get("point_rate", 1) or 1
    pts = p["price"] * rate // 100
    price_block = [f"✅実質¥{p['price'] - pts:,}",
                   f"（価格¥{p['price']:,} − {pts:,}pt／ポイント{rate}倍{'・送料無料' if ship else ''}）"]
    review = f"⭐{p.get('review_avg', 0)}（レビュー{p['review_count']:,}件）" if p.get("review_count") else ""
    lines = [_hook(p), "", *price_block, *( [deadline] if deadline else [] ), "",
             short_name(p["name"], 30), *( [review] if review else [] ),
             p["url"], tags, f"※{short_stamp}時点", "【PR】"]
    text = "\n".join(lines)
    i = lines.index(short_name(p["name"], 30))
    for limit in (24, 18, 12, 8):   # 商品名を段階的に短くする（必ず終わる）
        if x_weight(text) <= 280:
            break
        lines[i] = short_name(p["name"], limit)
        text = "\n".join(lines)
    if x_weight(text) > 280 and review:
        lines.remove(review)
        text = "\n".join(lines)
    return text


def refresh_points(api, posts, cfg):
    """最新の倍率で理由を作り直す。倍率が条件を下回った『ポイントだけ』の候補は外す。"""
    out = []
    for p in posts:
        d = api.item_detail(p["item_code"])
        if d:
            # 終了日時が過ぎた倍率は無効（APIが古い倍率を返すことがある）
            try:
                if d["point_end"] and datetime.strptime(d["point_end"][:16], "%Y-%m-%d %H:%M") < datetime.now():
                    d["point_rate"], d["point_end"] = 1, ""
            except ValueError:
                pass
            p.update(d)
            p["reasons"] = [r for r in p["reasons"] if "ポイント" not in r]
            if p["point_rate"] >= cfg["ranking_rules"]["high_point_rate"]:
                p["reasons"].append(f"💰 ポイント{p['point_rate']}倍")
        if p["reasons"]:
            out.append(p)
    return out


GENRE_TAGS = {
    "パソコン・周辺機器": "#ガジェット", "家電": "#家電", "美容・コスメ": "#スキンケア",
    "ダイエット・健康": "#健康", "日用消耗品": "#日用品", "ペット・ペットグッズ": "#ペット",
}


# ---------------- ③ 最安値ウォッチ ----------------
def genre_weights():
    """投稿の反応から学習したジャンルの倍率（performance.py が毎晩作る）。無ければ空。"""
    return load_json(DATA / "genre_weights.json", {}).get("product", {})


GENRE_PAT = {
    "スキンケア・美容": r"化粧水|美容液|クレンジング|洗顔|日焼け止め|ヘア|シャンプー|まつげ|コスメ|ハンドクリーム|美容",
    "掃除・洗濯・日用品": r"トイレ|洗剤|柔軟剤|掃除|カビ|ティッシュ|ゴミ袋|除菌|湿気|ソープ|キッチンペーパー|入浴剤|歯磨き",
    "食品・おやつ": r"チョコ|カレー|ナッツ|オートミール|米|コーヒー|茶|水|炭酸",
    "お酒": r"ビール|ハイボール|サワー|日本酒|ワイン",
    "健康": r"プロテイン|サプリ|ビタミン|健康",
    "キッチン": r"包丁|キッチン|水筒",
    "インテリア・収納": r"収納|スタンド|タオル|靴下",
    "ペット": r"猫砂|ペット|キャット|ドッグ|ちゅ～る|ちゅーる",
    "家電・ガジェット": r"充電|イヤホン|バッテリー|ライト|加湿器|マウス|ケーブル|毛布|パソコン|家電",
}


def genre_of(text):
    for g, pat in GENRE_PAT.items():
        if re.search(pat, text):
            return g
    return None


def rotation_slot(today=None):
    """商品の入れ替えは週2回（物販は月曜・金曜。月→金は中3日）。2026-12-20 持ち主「価格は毎日、商品の入れ替えは週2回。物販は月金・ファッション火土・動画水日・ゲーム木月・マンガ金火」。
    2026-12-21（月）は、6個に揃える作り直しを前日にしたため区切りに数えない。"""
    from datetime import date, timedelta
    t = today or date.today()
    anchor = date(2026, 12, 21)
    n, d = 0, anchor
    while d < t:
        d += timedelta(days=1)
        if d.weekday() in (0, 4):
            n += 1
    return n


def refresh_cached_prices(api, results, picks):
    """入れ替えない日も、価格・ポイント・レビュー件数は毎日取り直す（楽天）。取れない商品は前回の値のまま。"""
    n = 0
    for grp in [picks or []] + [r.get("items", []) for r in results]:
        for it in grp:
            code = it.get("item_code")
            if not code or it.get("mall") == "yahoo" or ":" not in str(code):
                continue
            try:
                d = api.item_detail(code)
            except Exception:
                d = None
            if not d:
                continue
            try:
                if d["point_end"] and datetime.strptime(d["point_end"][:16], "%Y-%m-%d %H:%M") < datetime.now():
                    d["point_rate"], d["point_end"] = 1, ""
            except ValueError:
                pass
            it.update(d)
            if "effective" in it:
                it["effective"] = round(it["price"] * (1 - it["point_rate"] / 100))
            n += 1
    print(f"   価格・ポイントを取り直した商品：{n}")


def todays_watchlist(cfg, today):
    """更新のたびにカテゴリを全部入れ替える（ユーザー指定「全入れ替え」）。
    watchlist と watchlist_pool を1つの輪にして、1日4回の更新ごとに次の9カテゴリへ進む。"""
    allc = cfg["watchlist"] + cfg.get("watchlist_pool", [])
    n = min(len(cfg["watchlist"]) + cfg.get("pool_per_day", 0), len(allc))
    # 反応が良いジャンル（倍率1.2以上）のカテゴリは輪の中に2回入れて、出る回数を多くする（2026-10-05 ユーザー指定）
    gw = genre_weights()
    allc = [c for c in allc for _ in range(2 if gw.get(genre_of(c["name"] + " " + (c.get("keyword") or "")), 1.0) >= 1.2 else 1)]
    # 何回目の更新かを数えて、前回の続きのカテゴリから始める（定時実行が遅れても重ならない）
    rot = load_json(DATA / "rotation.json", {"next": 0})
    start = rot["next"] % len(allc)
    rot.update({"next": (start + n) % len(allc), "updated": today})
    save_json(DATA / "rotation.json", rot)
    out, names = [], set()
    for i in range(len(allc)):
        c = allc[(start + i) % len(allc)]
        if c["name"] not in names:
            out.append(c); names.add(c["name"])
        if len(out) == n:
            break
    # 反応が良いジャンルを上に並べる
    out.sort(key=lambda c: -gw.get(genre_of(c["name"] + " " + (c.get("keyword") or "")), 1.0))
    return out


COLOR_WORDS = r"(ブラック|ホワイト|白|黒|ピンク|ブルー|グレー|レッド|グリーン|ベージュ|パープル|紫|ネイビー|シルバー|ゴールド|イエロー|オレンジ|ブラウン|クリーム|色|カラー)"


def dedupe_key(it):
    """色違い・同じ商品の出品違いをまとめるためのキー（商品名の頭の部分から色の言葉と記号を除いたもの）。"""
    n = re.sub(COLOR_WORDS, "", short_name(it["name"], 80))
    n = re.sub(r"[\s　・/｜|()（）\[\]【】,，、。!！?？\-]", "", n)
    return n[:14]


def _grams(it):
    n = re.sub(COLOR_WORDS, "", short_name(it["name"], 40))
    n = re.sub(r"[\s　・/｜|()（）\[\]【】,，、。!！?？\-~〜]", "", n)
    return {n[i:i + 2] for i in range(len(n) - 1)}


def same_product(a, b):
    """名前の頭40字の2文字の組がどれだけ重なるか（出品違い・表記ゆれの同じ商品を見分ける）。"""
    ga, gb = _grams(a), _grams(b)
    return bool(ga and gb) and len(ga & gb) / min(len(ga), len(gb)) >= 0.5


STOP_TOKENS = {"セット", "プレゼント", "ギフト", "ギフトセット", "ランキング", "オーガニック", "ダイエット", "アソート",
               "アソートセット", "まとめ買い", "ポイント", "クーポン", "レビュー", "リットル", "ミネラルウォーター", "ティーバッグ"}


def maker_tokens(it, ignore=""):
    """商品名の中のメーカー名・ブランド名らしい語（カタカナ・英字で5文字以上）。項目名に含まれる語は除く。"""
    toks = set(re.findall(r"[ァ-ヴー]{5,}|[A-Za-z][A-Za-z0-9&]{4,}", short_name(it["name"], 60)))
    return {t for t in toks if t not in STOP_TOKENS and t.lower() not in ignore.lower()}


def is_dup(it, chosen, ignore=""):
    """同じ商品（出品違い・表記ゆれ・同じメーカーの同じ系統）なら True。"""
    mt = maker_tokens(it, ignore)
    return any(same_product(it, c) or (mt & maker_tokens(c, ignore)) for c in chosen)


# ---- 一度サイトに出した商品は二度と出さない（ユーザー指定「ガラッと入れ替える」） ----
SHOWN_DAYS = 14   # 2026-11-12 ユーザー指定「サイトの商品が減ってしょぼい」：直近14日に出した商品だけ除く（以前は永久に除外→出せる商品が尽きて欄が消えた）


def load_shown():
    d = load_json(DATA / "shown_items.json", {})
    cut = (datetime.now() - timedelta(days=SHOWN_DAYS)).strftime("%Y-%m-%d")
    return {"codes": {k: v for k, v in d.get("codes", {}).items() if str(v) >= cut},
            "keys": {k: v for k, v in d.get("keys", {}).items() if str(v) >= cut}}


def was_shown(sh, it):
    return it["item_code"] in sh["codes"] or dedupe_key(it) in sh["keys"]


def mark_shown(sh, items, today):
    for it in items:
        sh["codes"][it["item_code"]] = today
        sh["keys"][dedupe_key(it)] = today


RANK_TO_GENRE = {"美容・コスメ": "スキンケア・美容", "日用消耗品": "掃除・洗濯・日用品", "ダイエット・健康": "健康",
                 "家電": "家電・ガジェット", "パソコン・周辺機器": "家電・ガジェット",
                 "ペット・ペットグッズ": "ペット", "キッチン用品": "掃除・洗濯・日用品", "インテリア・寝具": "インテリア",
                 "日用品雑貨": "掃除・洗濯・日用品"}


PICK_MIN_RATE = 6    # 「ポイント倍率が高い商品」はポイント6倍以上だけ（2026-11-23 坂田さん「5倍以下は表示しない」）
PICK_MAX = 8         # 楽天の商品は最大8点（同「商品数少なくして」）。Amazon注目は2点


PICK_JUNK = re.compile(r"ゴミ箱|ごみ箱|ダストボックス|収納ボックス|収納ケース|防犯カメラ|見守りカメラ|監視カメラ|デリケートゾーン|スライサー|ネジ|ボルト|工具|替刃|替え刃|シール|ステッカー")   # 地味で衝動買いされにくい物は出さない（2026-11-24 坂田さん「売れそうなの頼む」）


def fresh_picks(api, cfg, posts, sh, per_genre=2):
    """上の欄：まだ出していない1万円未満で、ポイント2倍以上の商品だけをジャンルごとに集める（1倍は出さない＝ユーザー指定）。
    ランキングを上から見て、足りなければポイントアップ中の商品検索（pointRateFlag=1）で補う。
    ランキングの倍率は古いことがあるので、選んだ商品は検索APIで倍率を取り直して確かめる。"""
    out, heads = [], set()   # heads：商品名の最初の語（同じ商品の別ショップ出品を、ジャンルをまたいで1つにする）
    if cfg.get("picks_from_watchlist"):   # ポイントの欄も、検索が多いジャンル（watchlist）の中から選ぶ（2026-12-09 持ち主「掲載する商品はGoogleトレンドが前提」）
        for w in cfg["watchlist"]:
            cands = []
            for page in (1, 2, 3):
                try:
                    pool = api.search_cheapest(w["keyword"], MIN_PRICE, MAX_PRICE, page=page, sort="-reviewCount", point_only=True)
                except RuntimeError:
                    break
                cands += [it for it in pool
                          if MIN_PRICE <= it["price"] <= MAX_PRICE and it["review_count"] >= MIN_REV and it.get("point_rate", 1) >= PICK_MIN_RATE
                          and relevant(it, w) and not any(n in it["name"] for n in w.get("ng_words", []))
                          and not PICK_JUNK.search(it["name"]) and not OLD_NG.search(short_name(it["name"], 80)) and not ELEC_NG.search(it["name"])
                          and not was_shown(sh, it)]
                if len(cands) >= 3 or len(pool) < 30:
                    break
            for it in cands:
                head = (short_name(it["name"], 80).split() or [""])[0]
                if (len(head) >= 4 and head in heads) or is_dup(it, out):
                    continue
                heads.add(head); out.append({"genre": w["name"], "_head": head, **it})
                break
        return out
    gw = genre_weights()
    for g in cfg["ranking_genres"]:
        cands, keys = [], set()
        w = gw.get(RANK_TO_GENRE.get(g["name"]), 1.0)
        per_genre = 3 if w >= 1.2 else (1 if w < 0.8 else 2)   # 反応が良いジャンルは多めに
        if BF_ON:
            per_genre += 1   # ブラックフライデー中は倍率の高い商品を1ジャンルあたり1件多く

        def take(pool):
            for it in pool:
                k = dedupe_key(it)
                w = (short_name(it["name"], 80).split() or [""])[0]
                if (not MIN_PRICE <= it["price"] <= MAX_PRICE or it["review_count"] < MIN_REV or it.get("point_rate", 1) < PICK_MIN_RATE
                        or PICK_JUNK.search(it["name"]) or OLD_NG.search(short_name(it["name"], 80)) or ELEC_NG.search(it["name"])
                        or was_shown(sh, it) or k in keys or (len(w) >= 4 and w in heads)):
                    continue
                keys.add(k); cands.append({"genre": g["name"], "_head": w, **it})

        for page in range(1, 11):
            try:
                pool = api.ranking(g["genre_id"], page=page)
            except RuntimeError:
                break
            if not pool:
                break
            take(pool)
            if len(cands) >= per_genre * 3:
                break
        for page in range(1, 4):
            if len(cands) >= per_genre * 3:
                break
            try:
                take(api.search_cheapest(None, MIN_PRICE, MAX_PRICE, page=page, sort="-reviewCount",
                                         genre_id=g["genre_id"], point_only=True))
            except RuntimeError:
                break
        # 売れ筋（ジャンルのランキング上位）を最優先。5位ごとの帯の中で、ポイント倍率が高い順（2026-11-24 坂田さん「売れそうなの頼む」）
        cands.sort(key=lambda p: ((p.get("rank") or 99) // 5, -p.get("point_rate", 1), -p.get("review_count", 0)))
        chosen = []
        for c in cands:
            d = api.item_detail(c["item_code"])
            if d:
                try:
                    if d["point_end"] and datetime.strptime(d["point_end"][:16], "%Y-%m-%d %H:%M") < datetime.now():
                        d["point_rate"] = 1
                except ValueError:
                    pass
                c.update(price=d["price"], point_rate=d["point_rate"])
            if c["point_rate"] < PICK_MIN_RATE or not MIN_PRICE <= c["price"] <= MAX_PRICE:
                continue
            if (len(c["_head"]) >= 4 and c["_head"] in heads) or is_dup(c, out + chosen):
                continue
            heads.add(c["_head"]); chosen.append(c)
            if len(chosen) == per_genre:
                break
        out += chosen
    return out


def relevant(it, w):
    """項目名と関係ある商品か。検索用に語を詰め込んだ商品名が多いので、商品名の頭（30字）に必須語があるかで見る。"""
    must = w.get("must_words")
    if not must:
        return True
    head = short_name(it["name"], 80)[:30]
    return any(m in head for m in must)


def price_watch(api, cfg, today, exclude=None, sh=None, picks_shown=None, yahoo=None):
    """exclude：ほかの欄にすでに出している商品コード（項目をまたいだ重複を避ける）
    sh：これまでに出した商品（出したものは除き、まだ出していない中で実質価格の安い順）"""
    shown = set(exclude or [])
    sh = sh or {"codes": {}, "keys": {}}
    seen_all = list(picks_shown or [])   # ほかの欄に出した商品（似た商品も除く）
    hist_path = DATA / "price_history.json"
    hist = load_json(hist_path, {})
    cutoff = (datetime.now() - timedelta(days=HISTORY_DAYS)).strftime("%Y-%m-%d")
    results = []

    todays = todays_watchlist(cfg, today)
    # 新しい商品が3件未満になった項目は出さず、控えのカテゴリ（watchlist_pool の残り）と入れ替える
    allc = cfg["watchlist"] + cfg.get("watchlist_pool", [])
    i = allc.index(todays[-1]) + 1 if todays else 0
    backups = [w for w in allc[i:] + allc[:i] if w not in todays]
    queue = todays + backups
    for qi, w in enumerate(queue):
        if len(results) >= len(todays):
            break
        # 安い順の上位はアクセサリーで埋まりがちなので、除外後に5件そろうまで最大3ページ見る
        # 美容・健康のように種類が多いものは sort=-reviewCount（人気順）で取り、その中で実質価格の安い順に並べる
        ng = w.get("ng_words", [])
        # 缶のお酒はメーカーが数社だけ。same_maker_ok の項目は、同じメーカーでも別の商品なら並べる（2026-12-14）
        dup = (lambda it, chosen, ignore="": any(same_product(it, c) for c in chosen)) if w.get("same_maker_ok") else is_dup
        items = []
        max_p = MAX_PRICE
        min_p = MIN_PRICE   # 項目ごとの価格帯より、全体の 1,980〜9,800円を優先
        for page in range(1, 11):
            batch = api.search_cheapest(w["keyword"], min_p, max_p, page=page,
                                        sort=w.get("sort", "+itemPrice"), genre_id=w.get("genre_id"))
            items += [it for it in batch
                      if not any(n in it["name"] for n in ng)
                      and it["review_count"] >= w.get("min_rev", MIN_REV)
                      and MIN_PRICE <= it["price"] <= MAX_PRICE
                      and relevant(it, w) and not OLD_NG.search(short_name(it["name"], 80)) and not ELEC_NG.search(it["name"])]   # 項目名と関係ない商品は出さない
            if len({it.get("shop") for it in items}) >= 6 or len(batch) < 30:   # 同じショップばかりだと重複除外で足りなくなるので、6ショップそろうまで見る
                break
        # ポイントアップ中の商品も追加で探す（倍率が高いほど実質価格が下がるので、最安の候補になりうる）
        try:
            extra = api.search_cheapest(w["keyword"], min_p, max_p,
                                        sort="-reviewCount", genre_id=w.get("genre_id"), point_only=True)
        except RuntimeError:
            extra = []
        seen = {it["item_code"] for it in items}
        items += [it for it in extra if it["item_code"] not in seen
                  and MIN_PRICE <= it["price"] <= MAX_PRICE
                  and relevant(it, w) and not ELEC_NG.search(it["name"])
                  and not any(n in it["name"] for n in ng)
                  and it["review_count"] >= w.get("min_rev", MIN_REV)]
        for it in items:
            # 実質価格＝価格−獲得ポイント（通常1倍=1%として計算）
            it["effective"] = round(it["price"] * (1 - it["point_rate"] / 100))
        items.sort(key=lambda x: -x["review_count"])   # 売れ筋（レビューの多い順）。安い順はやめた（2026-12-09）
        items_all = list(items)   # 過去に出した商品も含む全候補（6件に足りない分の補充用）
        items = [it for it in items if w.get("allow_repeat") or not was_shown(sh, it)]   # 季節の目玉などは、紹介済みでも出してよい（2026-12-09 持ち主）
        # 重複を除く：同じ商品（色違い・出品違い）は一番安い1件だけ、ほかの項目に出た商品も除く
        top, keys = [], set()
        for it in items:
            k = dedupe_key(it)
            k2 = ("shop", it.get("shop", ""))   # 1つの項目に同じショップは1件だけ（同じメーカーの出品違いを避ける）
            k3 = "".join(short_name(it["name"], 80).split()[:3])   # 別ショップの同じ商品（名前の最初の3語が同じ）
            if it["item_code"] in shown or k in keys or k2 in keys or k3 in keys or dup(it, top + seen_all, w["name"] + " " + (w.get("keyword") or "")):
                continue
            keys.update([k, k2, k3]); shown.add(it["item_code"]); top.append(it)
            if len(top) == 6:   # 6件（パソコン・スマホとも3列で、2行ちょうど並ぶ）（2026-11-25 坂田さん「1行3列にして、不足分は補って」）
                break

        n_fresh = len(top)
        if n_fresh < 6:   # 新しい商品が6件に足りない分は、過去に出した商品で補う（2026-11-25 坂田さん「無洗米・日本酒…6個入れて」）
            for it in items_all:
                if len(top) >= 6:
                    break
                k = dedupe_key(it)
                k2 = ("shop", it.get("shop", ""))
                k3 = "".join(short_name(it["name"], 80).split()[:3])
                if it["item_code"] in {t["item_code"] for t in top} or k in keys or k2 in keys or k3 in keys or dup(it, top + seen_all, w["name"] + " " + (w.get("keyword") or "")):
                    continue
                keys.update([k, k2, k3]); shown.add(it["item_code"]); top.append(it)
        if not top and w.get("min_rev") != 0:   # 0件も「3点以下」なので、件数の条件を外してやり直す
            queue.insert(qi + 1, dict(w, min_rev=0))
            continue
        if not top:   # 紹介済みで補っても1件も無い項目だけ外す（2026-12-14 持ち主「項目数を増やして豊かに」）
            print(f"   ・{w['name']}：条件に合う商品が無いので今回は出さない")
            for it in top:
                shown.discard(it["item_code"])
            continue
        seen_all += top
        # Yahoo!ショッピング（バリューコマース）の同じカテゴリから、実質価格の安い2件（2026-10-13 Yahoo!アフィリエイト開始）
        # 2026-10-16 ユーザー指定「楽天ばかりだからヤフーも半々に」：1カテゴリ4件を 楽天2・Yahoo2 にする（Yahooが足りない分は楽天で埋める）
        ys = []
        if yahoo and yahoo.ready:
            try:
                q = w.get("keyword") or w["name"]
                cand, seen_y = [], set()
                for sort in ("-score", "-review_count"):
                    for y in yahoo.search(q, MIN_PRICE, MAX_PRICE, results=50, sort=sort):
                        if y["item_code"] in seen_y:
                            continue
                        seen_y.add(y["item_code"])
                        if (y["review_count"] >= w.get("min_rev", MIN_REV) and relevant(y, w) and not OLD_NG.search(short_name(y["name"], 80)) and not ELEC_NG.search(y["name"])
                                and not any(n in y["name"] for n in ng) and (w.get("allow_repeat") or not was_shown(sh, y))):
                            cand.append(y)
                cand.sort(key=lambda y: -y["review_count"])
                if not cand:   # 新しい商品が無ければ、紹介済みも含めて選ぶ
                    cand = sorted((y for y in yahoo.search(q, MIN_PRICE, MAX_PRICE, results=50, sort="-review_count")
                                   if y["review_count"] >= w.get("min_rev", MIN_REV) and relevant(y, w) and not OLD_NG.search(short_name(y["name"], 80))
                                   and not ELEC_NG.search(y["name"]) and not any(n in y["name"] for n in ng)), key=lambda y: -y["review_count"])
                ykeys = set()
                for y in cand:
                    k2 = ("shop", y.get("shop", ""))
                    if k2 in ykeys or dup(y, ys + top + seen_all):
                        continue
                    ykeys.add(k2); ys.append(y)
                    if len(ys) == 3:
                        break
            except Exception as e:
                print(f"   ⚠ Yahoo検索に失敗（{w['name']}）: {e}", file=sys.stderr)
        keep = max(3, 6 - len(ys))
        _tot = len(top[:keep]) + len(ys)
        _mr = w.get("min_rev")
        # 6点に足りない項目は、レビュー件数の条件をゆるめて選び直す（2026-12-14 3点以下は条件なし／2026-12-19 持ち主「4個とかやめて6個埋めて・チープに見える」で、5点以下は100件以上に）
        # 段階：標準(1000)→100→10→0。6点に届くまで、1段ずつゆるめる（2026-12-20 福袋・ワイン・タオル等が4点のまま残ったため）
        _next = 100 if (_mr is None or _mr > 100) else (10 if _mr > 10 else 0)
        if _tot < 6 and _mr != 0:
            for it in top:
                shown.discard(it["item_code"])
            del seen_all[len(seen_all) - len(top):]
            queue.insert(qi + 1, dict(w, min_rev=_next))
            continue
        if _tot < 6 and not w.get("allow_repeat"):
            # 条件を最大にゆるめても6点に届かない＝紹介済みの商品が尽きている。この項目だけ、紹介済みの商品も出してよいことにして選び直す（空白を作らない・2026-12-20）
            for it in top:
                shown.discard(it["item_code"])
            del seen_all[len(seen_all) - len(top):]
            queue.insert(qi + 1, dict(w, allow_repeat=True, min_rev=100))
            continue
        for it in top[keep:]:
            shown.discard(it["item_code"])
        top = top[:keep]
        h = [x for x in hist.get(w["name"], []) if x["date"] >= cutoff and x["date"] != today]
        if top:
            h.append({"date": today, "min_effective": min(i["effective"] for i in top), "min_price": min(i["price"] for i in top)})
        hist[w["name"]] = h

        past = [x["min_effective"] for x in h if x["date"] != today]
        results.append({
            "yahoo": ys,
            "why": w.get("why", ""),
            "alcohol": w.get("alcohol", False),
            "name": w["name"],
            "items": top,
            "low_30": min([x["min_effective"] for x in h if x["date"] >= (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")] or [None]) if h else None,
            "is_new_low": bool(top and past and min(i["effective"] for i in top) < min(past)),
            "days": len(h),
        })

    save_json(hist_path, hist)
    return results


def _next_keywords(key, words, n):
    """rotation.json に位置を覚えて、更新のたびに次のキーワードへ進む。"""
    rot = load_json(DATA / "rotation.json", {})
    i = rot.get(key, 0) % len(words)
    rot[key] = (i + n) % len(words)
    save_json(DATA / "rotation.json", rot)
    return [words[(i + j) % len(words)] for j in range(n)]


def furusato_items(api, cfg, sh, avoid, n=4):
    """ふるさと納税：寄付額1万円未満・レビュー10件以上・まだ出していない返礼品を、ポイント倍率が高い順に。"""
    words = cfg.get("furusato_keywords") or []
    if not words:
        return []
    cands = []
    for kw in _next_keywords("furusato", words, 2):
        for page in (1, 2):
            try:
                batch = api.search_cheapest(kw, 1000, FURUSATO_MAX, page=page, sort="-reviewCount")
            except RuntimeError:
                break
            cands += [it for it in batch if "ふるさと納税" in it["name"] and it["review_count"] >= 10
                      and it["price"] <= FURUSATO_MAX and not was_shown(sh, it)]
            if len(batch) < 30:
                break
    cands.sort(key=lambda it: (-it["point_rate"], -it["review_count"]))
    out = []
    for it in cands:
        if not is_dup(it, out + avoid):
            out.append(it)
        if len(out) == n:
            break
    return out


def hotel_items(api, cfg, sh, n=4):
    """ホテル・旅館：最安料金1万円未満・評価4.0以上・レビュー30件以上・まだ出していない宿を、評価が高い順に。"""
    words = cfg.get("hotel_keywords") or []
    if not words:
        return []
    cands = []
    for kw in _next_keywords("hotel", words, 2):
        try:
            batch = api.hotels(kw)
        except RuntimeError:
            continue
        good = [h for h in batch if 0 < h["price"] <= HOTEL_MAX and h["review_avg"] >= 4.0
                and h["review_count"] >= 30 and h["image"] and not was_shown(sh, h)]
        good.sort(key=lambda h: (-h["review_avg"], -h["review_count"]))
        cands += good[:n // 2 + 1]
    return cands[:n]


def amazon_cards(n=4):
    """Amazon注目商品（bot/data/amazon_sale.json・毎朝 amazon-sale-daily が更新）。価格は載せない（Amazon規約）。"""
    try:
        aj = json.loads((Path(__file__).resolve().parent / "data" / "amazon_sale.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    esc = html.escape
    out = []
    # 毎日、種類（プロテイン・コスメ・その他）を交互にして、日ごとに先頭をずらす（2026-11-24 坂田さん「アマゾンはずっとプロテイン固定？他のも混ぜて」）
    groups = {}
    for x in aj.get("items", []):
        w = x.get("why", "") + x.get("name", "")
        k = "protein" if "プロテイン" in w else ("beauty" if "ビューティー" in w else "other")
        groups.setdefault(k, []).append(x)
    day = datetime.now().timetuple().tm_yday
    keys = sorted(groups)
    keys = keys[day % len(keys):] + keys[:day % len(keys)] if keys else []
    picked = []
    for r in range(n):
        for k in keys:
            g = groups[k]
            if r < len(g) and len(picked) < n:
                picked.append(g[(r + day) % len(g)])
    seen_a, uniq = set(), []
    for x in picked:
        if x["asin"] not in seen_a:
            seen_a.add(x["asin"]); uniq.append(x)
    for x in uniq[:n]:
        out.append(f"<a class=card href='https://www.amazon.co.jp/dp/{esc(x['asin'])}?tag=ymnote-top-22' rel='sponsored nofollow noopener' target=_blank>"
                   f"<span class=gtag>Amazon注目</span><img src='{esc(x['image'])}' alt='{esc(short_name(x['name'], 40))}' loading=lazy>"
                   f"<span class=nm>{esc(short_name(x['name'], 40))}</span>"
                   f"<span class=rv>{esc(x.get('why', ''))}</span><span class=rv>価格はAmazonで確認</span>"
                   f"<span class='go amz'>Amazonで見る →</span></a>")
    return out


def cards_section(title, items, kind, note=""):
    """ふるさと納税・ホテルの画像カード欄。"""
    if not items:
        return ""
    esc = html.escape
    cards = []
    for it in items:
        img = f"<img src='{esc(it['image'])}' alt='{esc(short_name(it.get('name') or '', 40))}' loading=lazy>" if it.get("image") else "<div class=noimg>No Image</div>"
        if kind == "hotel":
            body = (f"<span class=gtag>{esc(it['area'])}{'・' + esc(it['station']) + '駅' if it.get('station') else ''}</span>{img}"
                    f"<span class=nm>{esc(short_name(it['name'], 40))}</span>"
                    f"<span class=yen>¥{it['price']:,}〜</span><span class=rv>1人あたりの最安料金</span>"
                    f"<span class=rv>⭐{it['review_avg']}（{it['review_count']:,}件）</span>"
                    f"<span class=go>楽天トラベルで見る →</span>")
        else:
            badge = f"<span class=hot>🔥ポイント{it['point_rate']}倍</span>" if it["point_rate"] >= 2 else ""
            body = (f"<span class=gtag>{esc(it['shop'][:20])}</span>{badge}{img}"
                    f"<span class=nm>{esc(short_name(it['name'].replace('【ふるさと納税】', ''), 40))}</span>"
                    f"<span class=yen>寄付額 ¥{it['price']:,}</span>"
                    f"<span class=pts>ポイント{it['point_rate']}倍（{it['price'] * it['point_rate'] // 100:,}pt）</span>"
                    f"<span class=rv>⭐{it['review_avg']}（{it['review_count']:,}件）</span>"
                    f"<span class=go>楽天ふるさと納税で見る →</span>")
        cards.append(f"<a class=card href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank>{body}</a>")
    return (f"<section><h2>{esc(title)}</h2>" + (f"<p class=meta>{esc(note)}</p>" if note else "")
            + "<div class=cards>" + "".join(cards) + "</div></section>")


ART_CSS = """.hist{display:block;margin-top:4px;font-size:13px;font-weight:700;color:#0f766e}.hist small{display:block;font-weight:400;font-size:11px;color:#5f5f5f}
.price{display:flex;gap:14px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin:10px 0}
.price img{width:120px;height:120px;object-fit:contain;background:#fff;border-radius:8px;flex:none}
.price .eff{display:block;font-size:22px;font-weight:800;color:var(--acc)} .price .calc{display:block;font-size:14px}
.price .rv{display:block;font-size:12px;color:var(--mut)}
body{font-family:Meiryo,"メイリオ","Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP",sans-serif}
"""


def update_articles(api, stamp):
    """比較記事の各商品に、商品画像と「実質価格（価格−ポイント）」を入れて、毎朝最新にする（2026-09-28 ユーザー指定）。
    楽天リンクの m=…/i/<番号>/ から商品を特定し、<!--price--> 〜 <!--/price--> の間を書き換える。"""
    esc = html.escape
    php = DATA / "article_price_history.json"
    ph = json.loads(php.read_text(encoding="utf-8")) if php.exists() else {}
    for f in sorted((SITE / "articles").glob("*.html")):
        t = f.read_text(encoding="utf-8")
        orig = t
        if "ART_CSS" not in t:
            t = t.replace("</style>", "/*ART_CSS*/" + ART_CSS + "</style>", 1)
        t = re.sub(r"価格・(?:ポイント・)?レビュー数は[^。<]*?時点のものです(?:（毎朝更新）)?。", f"価格・ポイント・レビュー数は{stamp}時点のものです。", t)
        _n = datetime.now()
        t = re.sub(r"【\d{1,2}/\d{1,2}更新】", f"【{_n.month}/{_n.day}更新】", t)
        parts = re.split(r"(?=<h2[ >])", t)
        for i, blk in enumerate(parts):
            # Yahoo!から選んだ商品（価格ブロックが「Yahoo!・レビュー」）：Yahoo!APIで取り直して、同じ形で更新（2026-11-25）
            if blk.startswith("<h2") and "Yahoo!・レビュー" in blk and "<!--price-->" in blk:
                try:
                    from yahoo import Yahoo as _Y
                    _yh = _yh_cache if "_yh_cache" in locals() else _Y(load_config(BASE))
                    _yh_cache = _yh
                    _ym = re.search(r"store\.shopping\.yahoo\.co\.jp%2F([^%]+)%2F([^%.]+)\.html", blk)
                    _am = re.search(r"<!--price-->.*?alt='([^']*)'", blk, re.S)
                    if not (_yh.ready and _ym and _am):
                        continue
                    _yk = f"{_ym.group(1)}/{_ym.group(2)}"
                    _hit = None
                    for _h in _yh.search(html.unescape(_am.group(1))[:40], results=40, sort="-review_count"):
                        _mm = re.search(r"store\.shopping\.yahoo\.co\.jp%2F([^%]+)%2F([^%.]+)\.html", _h["url"])
                        if _mm and f"{_mm.group(1)}/{_mm.group(2)}" == _yk:
                            _hit = _h
                            break
                    if not _hit:
                        continue
                    _price, _pts = int(_hit["price"]), int(_hit.get("point") or 0)
                    _rate = max(1, round(_pts * 100 / _price)) if _price else 1
                    _rv = f"Yahoo!・レビュー{int(_hit['review_count']):,}件 ★{_hit['review_avg']:g}" if _hit.get("review_count") else "Yahoo!"
                    _img = _hit.get("image") or ""
                    _box = ("<!--price--><div class=price>" + (f"<img src='{esc(_img)}' alt='{esc(html.unescape(_am.group(1)))}' loading=lazy>" if _img else "")
                            + f"<div><span class=eff>✅実質¥{_price - _pts:,}〜</span>"
                            f"<span class=calc>価格¥{_price:,}〜 − {_pts:,}pt〜（ポイント{_rate}%（LINEヤフー連携時））</span>"
                            f"<span class=rv>{esc(_rv)}</span></div></div><!--/price-->")
                    blk = re.sub(r"<!--price-->.*?<!--/price-->", lambda _m: _box, blk, flags=re.S)
                    # 買えるストアの価格も合わせる
                    blk = re.sub(r"(<small>)¥[\d,]+〜(</small><small class=pt>)ポイント\d+%（\+[\d,]+pt）", lambda _m: f"{_m.group(1)}¥{_price:,}〜{_m.group(2)}ポイント{_rate}%（+{_pts:,}pt）", blk, count=1)
                    parts[i] = blk
                except Exception as _e:
                    print("   Yahoo!商品の更新に失敗", _e, file=sys.stderr)
                continue
            m = re.search(r"item\.rakuten\.co\.jp%2F([^%]+)%2F[^%]+%2F&(?:amp;)?m=[^&]*%2Fi%2F(\d+)", blk)
            if not m or not blk.startswith("<h2"):
                continue
            try:
                items = api._get(SEARCH_URL, {"itemCode": f"{m.group(1)}:{m.group(2)}", "hits": 1}).get("Items", [])
            except Exception:
                items = []
            if not items:
                continue
            it = items[0]
            price, rate = int(it["itemPrice"]), int(it.get("pointRate") or 1)
            pts = price * rate // 100
            img = big_image(it).replace("_ex=300x300", "_ex=400x400")
            rv = f"楽天・レビュー{int(it.get('reviewCount') or 0):,}件 ★{it.get('reviewAverage')}" if it.get("reviewCount") else "楽天"
            # 価格の記録（毎朝・当サイト独自のデータ）：この30日の実質価格の幅と、いまが安いほうか
            key = f"{m.group(1)}:{m.group(2)}"
            day = datetime.now().date().isoformat()
            ph.setdefault(key, {})[day] = price - pts
            hist = {d: v for d, v in ph[key].items() if d >= (datetime.now().date() - timedelta(days=30)).isoformat()}
            hline = ""
            if len(hist) >= 7:
                lo, hi, now = min(hist.values()), max(hist.values()), price - pts
                if hi > lo:
                    pos = (now - lo) / (hi - lo)
                    tag = "いまは安いほう" if pos <= 0.25 else ("いまは高いほう" if pos >= 0.75 else "いまはふつう")
                else:
                    tag = "この期間ずっと同じ価格"
                first = min(ph[key])
                hline = (f"<span class=hist>📈 この{len(hist)}日の実質価格：¥{lo:,}〜¥{hi:,}（{tag}）"
                         f"<small>当サイトが毎朝記録（{first[5:].replace('-', '/')}〜）</small></span>")
            alt = esc(re.sub(r"【.*?】|\[.*?\]", "", it["itemName"])[:40].strip())
            box = (f"<!--price--><div class=price>" + (f"<img src='{esc(img)}' alt='{alt}' loading=lazy>" if img else "")
                   + f"<div><span class=eff>✅実質¥{price - pts:,}</span>"
                   f"<span class=calc>価格¥{price:,} − {pts:,}pt（ポイント{rate}倍）</span>"
                   f"<span class=rv>{esc(rv)}</span>{hline}</div></div><!--/price-->")
            if "<!--price-->" in blk:
                blk = re.sub(r"<!--price-->.*?<!--/price-->", box, blk, flags=re.S)
            else:
                blk = re.sub(r"<p>¥[\d,]+（楽天[^<]*）</p>", box, blk, count=1)
            parts[i] = blk
        t = "".join(parts)
        if t != orig:
            f.write_text(t, encoding="utf-8")
    php.write_text(json.dumps(ph, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def articles_html():
    """site/articles/ の記事を新しい順に一覧にする。"""
    arts = sorted((SITE / "articles").glob("*.html"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not arts:
        return ""
    items = []
    for f in arts:
        m = re.search(r"<title>(.*?)</title>", f.read_text(encoding="utf-8"))
        items.append(f"<li><a href='articles/{f.name}'>{m.group(1) if m else f.stem}</a></li>")
    return f"<section><h2>比較記事（選び方とおすすめ）</h2><ul>{''.join(items)}</ul></section>"


YH_QUERIES = ["プロテイン", "化粧水", "シャンプー", "洗顔フォーム", "コーヒー", "日焼け止め", "サプリメント", "洗濯洗剤", "ボディソープ", "ミネラルウォーター"]


CFG_PICKS_WL = False
WATCH = {}   # ジャンル名 → watchlistの項目（Yahoo!の商品にも同じ除外の言葉をかける）


def yahoo_cards(yahoo, n=4):
    """トップ「ポイント倍率が高い商品」にも、Yahoo!ショッピングの人気商品を混ぜる（2026-11-24 坂田さん「各項目Yahooも載せて・楽天に偏ってる」）。
    毎日キーワードを回し、レビュー100件以上・1,980〜9,800円・付与ポイントの率が高い順。1店舗1件。"""
    if not yahoo or not yahoo.ready:
        return ""
    esc = html.escape
    day = datetime.now().timetuple().tm_yday
    qs = [YH_QUERIES[(day * 2 + k) % len(YH_QUERIES)] for k in range(n)]
    out, shops, names = "", set(), []
    for q in qs:
        try:
            _w = WATCH.get(q, {})
            cand = [y for y in yahoo.search(q, MIN_PRICE, MAX_PRICE, results=50, sort="-score")
                    if y["review_count"] >= _w.get("min_rev", MIN_REV) and not OLD_NG.search(short_name(y["name"], 80)) and not ELEC_NG.search(y["name"])
                    and not any(n in y["name"] for n in _w.get("ng_words", [])) and (relevant(y, _w) if _w else True)]
        except Exception as e:
            print(f"   ⚠ Yahoo検索に失敗（{q}）: {e}", file=sys.stderr)
            continue
        cand.sort(key=lambda y: (-(y["point"] / max(y["price"], 1)), -y["review_count"]))
        for y in cand:
            if y.get("shop") in shops or short_name(y["name"], 12) in names:
                continue
            shops.add(y.get("shop")); names.append(short_name(y["name"], 12))
            img = (f"<img src='{esc(y['image'])}' alt='{esc(short_name(y['name'], 40))}' loading=lazy>" if y.get("image") else "<div class=noimg>No Image</div>")
            out += (f"<a class='card yh' href='{esc(y['url'])}' rel='sponsored nofollow noopener' target=_blank>"
                    f"<span class=gtag>Yahoo!ショッピング・{esc(q)}</span>{img}"
                    f"<span class=nm>{esc(short_name(y['name'], 40))}</span><span class=yen>¥{y['price']:,}</span>"
                    f"<span class=pts>{y['point']:,}pt付与（LINEヤフー連携時）</span>"
                    f"<span class=rv>⭐{y['review_avg']}（{y['review_count']:,}件）</span>"
                    f"<span class='go ygo'>Yahoo!で見る →</span></a>")
            break
    return out


def picks_html(picks, yahoo=None):
    """今日の注目：ランキングからジャンルごとに2件ずつ、画像付きカードで（毎日入れ替わる）。"""
    if not picks:
        return ""
    esc = html.escape
    by, cards = {}, []
    # ポイント倍率が高い順を優先（同じ倍率ならレビューが多い順）。ジャンルごとに最大2件
    seen = set()
    for p in sorted(picks, key=lambda p: (-p.get("point_rate", 1), -p.get("review_count", 0))):
        k = dedupe_key(p)
        if k in seen:
            continue
        if p.get("point_rate", 1) < PICK_MIN_RATE:
            continue
        if len(by.setdefault(p["genre"], [])) < 2:
            by[p["genre"]].append(p); seen.add(k)
    flat = sorted((it for items in by.values() for it in items),
                  key=lambda p: (-p.get("point_rate", 1), -p.get("review_count", 0)))[:PICK_MAX]
    for it in flat:
        g = it["genre"]
        if True:
            pt = ""
            badge = f"<span class=hot>🔥ポイント{it['point_rate']}倍</span>" if it.get("point_rate", 1) >= 2 else ""
            img = badge + (f"<img src='{esc(it['image'])}' alt='{esc(short_name(it.get('name') or '', 40))}' loading=lazy>" if it.get("image") else "<div class=noimg>No Image</div>")
            cards.append(
                f"<a class=card href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank>"
                f"<span class=gtag>{esc(g)}" + (f"・{it['rank']}位" if it.get("rank") else "") + f"</span>{img}"
                f"<span class=nm>{esc(short_name(it['name'], 40))}</span>"
                f"<span class=yen>¥{it['price']:,}</span>"
                f"<span class=pts>ポイント{it.get('point_rate', 1)}倍（{it['price'] * it.get('point_rate', 1) // 100:,}pt）</span>"
                f"<span class=rv>⭐{it['review_avg']}（{it['review_count']:,}件）</span>"
                f"<span class=go>楽天で見る →</span></a>")
    cards += [yahoo_cards(yahoo, 4)]
    if not CFG_PICKS_WL:   # 検索の多いジャンルから選ぶときは、ジャンルと関係ないAmazonの2点は出さない（2026-12-09）
        cards += amazon_cards(2)
    ttl = "🔥ブラックフライデー中：ポイント倍率が高い商品（楽天・Yahoo!・Amazonの人気商品から・毎日入れ替え）" if BF_ON else "ポイント倍率が高い商品（3日ごとに入れ替え）"
    return (f"<section><h2>{ttl}</h2>"
            "<div class=cards>" + "".join(cards) + "</div></section>")


AMZ_ICON = {"モバイルバッテリー": "🔋", "イヤホン": "🎧", "充電器": "🔌", "化粧水": "🧴", "日焼け止め": "☀️",
            "サプリ": "💊", "洗濯洗剤": "🧺", "柔軟剤": "🌸", "トイレ": "🚽", "ティッシュ": "🧻", "トイレットペーパー": "🧻",
            "ミネラルウォーター": "💧", "米": "🍚", "プロテイン": "💪", "シャンプー": "🫧", "歯ブラシ": "🪥", "加湿器": "💨", "マウス": "🖱️"}


def amazon_html(cfg, watch_names):
    """Amazonの紹介。APIが使えるまでは画像・価格は出せない（楽天の画像の流用も不可）ので、アイコンのカードで検索ページへ。"""
    tag = cfg.get("amazon_tag")
    if not tag:
        return ""
    esc = html.escape
    def icon(n):
        return next((v for k, v in AMZ_ICON.items() if k in n), "🛒")
    used = []
    try:
        arts = json.loads((DATA / "articles.json").read_text(encoding="utf-8"))
        for a in arts:
            for x in a.get("amazon", []):
                used.append(x)
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    cards = []
    for x in used:
        u = f"https://www.amazon.co.jp/s?k={urllib.parse.quote(x['kw'])}&tag={tag}"
        cards.append(f"<a class='card amzc' href='{esc(u)}' rel='sponsored nofollow noopener' target=_blank>"
                     f"<span class=gtag>実際に使ったもの</span><span class=ic>{icon(x['kw'])}</span>"
                     f"<span class=nm>{esc(x['hook'])}</span><span class=rv>{esc(x['body'][:48])}…</span>"
                     f"<span class='go amz'>Amazonで見る →</span></a>")
    for n in watch_names:
        u = f"https://www.amazon.co.jp/s?k={urllib.parse.quote(n)}&tag={tag}"
        cards.append(f"<a class='card amzc' href='{esc(u)}' rel='sponsored nofollow noopener' target=_blank>"
                     f"<span class=gtag>Amazonの売れ筋から探す</span><span class=ic>{icon(n)}</span>"
                     f"<span class=nm>{esc(n)}</span><span class='go amz'>Amazonで比べる →</span></a>")
    return ""  # Amazonの検索結果へのリンク（同じ商品ではない）は出さない（2026-11-14）


def kobo_section(api, cfg, today):
    """本（楽天Kobo電子書籍）：ジャンルごとに、人気上位から日替わりで4冊＋新着2冊。"""
    secs = cfg.get("kobo_sections") or []
    if not secs:
        return ""
    esc = html.escape
    n = datetime.strptime(today, "%Y-%m-%d").toordinal()
    out, shown = [], set()
    # 2日以内に読み取ったポイントだけ使う
    raw = load_json(DATA / "book_points.json", {})
    lim = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=2)).strftime("%Y-%m-%d")
    book_points = {k: v for k, v in raw.items() if v.get("date", "") >= lim}
    for sec in secs:
        popular, newest = [], []
        try:
            for gid in sec["genres"]:
                popular += api.kobo_books(gid, "reviewCount", 30)
                newest += [b for b in api.kobo_books(gid, "-releaseDate", 20) if b["price"] > 0][:4]
        except RuntimeError as e:
            print(f"   ⚠ Koboの取得に失敗（{sec['name']}）: {e}", file=sys.stderr)
            continue
        uniq = {}
        for b in sorted(popular, key=lambda b: -b["review_count"]):
            if b["item_number"] not in uniq and b["price"] > 0:
                uniq[b["item_number"]] = b
        popular = list(uniq.values())[:30]
        if not popular:
            continue
        # Chromeで読み取ったポイント（毎朝6:40のタスク）があれば、還元率が高い順に並べる
        for b in popular:
            pinfo = book_points.get(b["item_number"])
            b["rate"] = pinfo["rate"] if pinfo else 1
            b["pts"] = pinfo["points"] if pinfo else b["price"] // 100
        books = []
        if any(b["rate"] > 1 for b in popular) or book_points:
            ranked = sorted(popular, key=lambda b: (-b["rate"], -b["pts"], -b["review_count"]))
            for b in ranked:
                if b["item_number"] not in shown:
                    books.append(("ポイント" if b["rate"] > 1 else "人気", b)); shown.add(b["item_number"])
                if len(books) == 4:
                    break
        else:
            start = (n * 4) % len(popular)
            for i in range(len(popular)):
                b = popular[(start + i) % len(popular)]
                if b["item_number"] not in shown:
                    books.append(("人気", b)); shown.add(b["item_number"])
                if len(books) == 4:
                    break
        for b in newest:
            if b["item_number"] not in shown and len(books) < 6:
                books.append(("新着", b)); shown.add(b["item_number"])
        cards = []
        for tag, b in books:
            img = (f"<span class=hot>🔥ポイント{b['rate']}倍</span>" if b.get("rate", 1) >= 2 else "") + (f"<img class=book src='{esc(b['image'])}' alt='{esc(short_name(b.get('title') or b.get('name') or '', 40))}' loading=lazy>" if b.get("image") else "<div class=noimg>No Image</div>")
            rv = f"⭐{b['review_avg']}（{b['review_count']:,}件）" if b["review_count"] else "レビューはまだありません"
            cards.append(
                f"<a class=card href='{esc(b['url'])}' rel='sponsored nofollow noopener' target=_blank>"
                f"<span class=gtag>{tag}・{esc(b['author'][:16])}</span>{img}"
                f"<span class=nm>{esc(short_name(b['title'], 40))}</span>"
                f"<span class=yen>¥{b['price']:,}</span><span class=pts>ポイント{b.get('rate', 1)}倍（{b.get('pts', b['price'] // 100):,}pt）</span>"
                f"<span class=rv>{rv}</span><span class=go>楽天Koboで見る →</span></a>")
        out.append(f"<section><h2>{esc(sec['name'])}の本（楽天Kobo電子書籍・ポイント還元が高い順）</h2>"
                   "<div class=cards>" + "".join(cards) + "</div></section>")
    return "".join(out)


def cat_nav(results):
    """項目が多いので、上に「項目へ移動」の文字リンクを並べる（丸ボタンの枠はやめた：2026-12-19 持ち主「見づらい・すっきり」）。"""
    links = "".join(f"<a href='#c{i}' style='text-decoration:none;color:#44403c;font-size:13px;font-weight:600;padding:5px 0;white-space:nowrap'>{html.escape(r['name'])}</a>"
                    for i, r in enumerate(results, 1))
    return f"<nav aria-label='項目へ移動' style='display:flex;flex-wrap:wrap;gap:2px 16px;margin:6px 0 14px;padding:6px 0 8px;border-top:1px solid var(--line,#e7e5e4);border-bottom:1px solid var(--line,#e7e5e4)'>{links}</nav>" if links else ""


def render_site(cfg, results, stamp, picks=None, books_html="", bottom_html="", yahoo=None):
    esc = html.escape
    if cfg.get("picks_from_watchlist"):   # ポイントの欄のYahoo!も、同じ「検索が多いジャンル」から（2026-12-09）
        YH_QUERIES[:] = [w["name"] for w in cfg["watchlist"]]
        WATCH.update({w["name"]: w for w in cfg["watchlist"]})
        global CFG_PICKS_WL
        CFG_PICKS_WL = True
    sections = []   # ZOZOTOWNの売れ筋はファッションページ（fashion_hub.py）へ移した（2026-12-09）
    results = [r for r in results if len(r['items']) + len(r.get('yahoo', [])) >= 2]   # 1点だけの項目は出さない（寂しく見えるため）
    for r in results:
        rows = []
        for i, it in enumerate(r["items"], 1):
            # 上の欄と同じ、画像中心のカード
            badge = f"<span class=hot>🔥ポイント{it['point_rate']}倍</span>" if it["point_rate"] >= 2 else ""
            img = badge + (f"<img src='{esc(it['image'])}' alt='{esc(short_name(it.get('name') or '', 40))}' loading=lazy>" if it.get("image") else "<div class=noimg>No Image</div>")
            rows.append(
                f"<a class=card href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank>"
                f"<span class=gtag>レビュー数{i}位</span>{img}"
                f"<span class=nm>{esc(short_name(it['name'], 40))}</span>"
                f"<span class=yen>¥{it['price']:,}</span>"
                f"<span class=pts>ポイント{it['point_rate']}倍（{it['price'] * it['point_rate'] // 100:,}pt）</span>"
                f"<span class=rv>⭐{it['review_avg']}（{it['review_count']:,}件）</span>"
                f"<span class=go>楽天で見る →</span></a>")
        for it in r.get("yahoo", []):
            img = (f"<img src='{esc(it['image'])}' alt='{esc(short_name(it.get('name') or '', 40))}' loading=lazy>" if it.get("image") else "<div class=noimg>No Image</div>")
            rows.append(
                f"<a class='card yh' href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank>"
                f"<span class=gtag>Yahoo!ショッピング</span>{img}"
                f"<span class=nm>{esc(short_name(it['name'], 40))}</span>"
                f"<span class=yen>¥{it['price']:,}</span>"
                f"<span class=pts>{it['point']:,}pt付与（LINEヤフー連携時）</span>"
                f"<span class=rv>⭐{it['review_avg']}（{it['review_count']:,}件）</span>"
                f"<span class='go ygo'>Yahoo!で見る →</span></a>")
        rows = [x for x in rows if "card yh" not in x][:3] + [x for x in rows if "card yh" in x][:3] if any("card yh" in x for x in rows) else rows[:6]   # 1項目6点（楽天3＋Yahoo!3・2026-12-14 持ち主「ファッションページぐらい豊かに」）
        badge = ""
        low = ""   # 「直近30日の実質最安」の表記は不要（2026-11-24 坂田さん「意味がわからない表記」）
        low = ""   # 検索の倍率など、選んだ理由はお客さんに見せない（2026-12-09 持ち主「消費者にとっては関係ない」）
        amz = ""
        if False:  # Amazonの検索結果へのリンクは出さない（同じ商品のページにつながらないため・2026-11-14）
            kw = urllib.parse.quote(r.get("amazon_keyword") or r["name"])
            amz = (f"<p class=amz><a href='https://www.amazon.co.jp/s?k={kw}&tag={cfg['amazon_tag']}' "
                   f"rel='sponsored nofollow noopener' target=_blank>Amazonで「{esc(r['name'])}」を見る →</a></p>")
        if r.get("alcohol"):
            low = (low + "　" if low else "") + "※お酒は20歳になってから。20歳未満の飲酒は法律で禁止されています。"
        sections.append(
            f"<section id=c{len(sections) + 1}><h2>{esc(r['name'])}の人気商品 {badge}</h2><p class=meta>{low}</p>{amz}"
            f"<div class=cards>{''.join(rows) or '<p class=meta>該当なし</p>'}</div></section>"
        )

    page = f"""<!doctype html><html lang=ja><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>{esc(cfg['site_title'])}</title>
<meta name=description content="買う前に、遊ぶ前に、観る前に、比べて選べる。楽天・Yahoo!・Amazonの実質価格、ファッションの人気ランキング、ゲームの発売日と価格、無料マンガ、ドラマ・映画・アニメの配信情報を毎日更新。">
<style>
:root{{--bg:#fafaf9;--fg:#1c1917;--mut:#665d55;--line:#e7e5e4;--acc:#bf0000;--card:#fff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1c1917;--fg:#f5f5f4;--mut:#a8a29e;--line:#44403c;--acc:#f87171;--card:#292524}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 Meiryo,"メイリオ","Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP",sans-serif}}
main{{max-width:860px;margin:auto;padding:16px}}
.disc{{font-size:11px;color:var(--mut);margin:4px 0 12px}}
.intro{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 16px;font-size:14px}} .intro ul{{margin:4px 0;padding-left:1.2em}} .intro p{{margin:4px 0}}
.pr{{border:1px solid var(--line);background:var(--card);padding:8px 12px;border-radius:8px;font-size:13px;color:var(--mut)}}
section{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:16px 0}}
h1{{font-size:22px}} h2{{font-size:17px;margin:4px 0}}
.scroll{{overflow-x:auto}} table{{width:100%;border-collapse:collapse}}
th,td{{border-bottom:1px solid var(--line);padding:8px 6px;text-align:left;vertical-align:top}}
.num{{text-align:right;white-space:nowrap}} .eff{{font-weight:700;color:var(--acc)}}
.n{{color:var(--mut)}} .shop,.meta{{font-size:12px;color:var(--mut);margin:0}}
.amz a{{display:inline-block;margin:6px 0 2px;padding:6px 12px;border-radius:8px;background:#ff9900;color:#111;text-decoration:none;font-weight:600;font-size:13px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px}}
.card{{display:flex;flex-direction:column;gap:4px;border:1px solid var(--line);border-radius:12px;padding:10px;text-decoration:none;color:inherit;background:var(--card);box-shadow:0 2px 6px rgba(0,0,0,.06);transition:transform .15s}}
.card:hover{{transform:translateY(-2px)}}
.card img{{width:100%;aspect-ratio:1;object-fit:contain;background:#fff;border-radius:8px}}
.card img.book{{aspect-ratio:3/4}}
.noimg{{width:100%;aspect-ratio:1;display:flex;align-items:center;justify-content:center;background:#f3f3f3;color:#5f5f5f;border-radius:8px;font-size:12px}}
.card{{position:relative}} .hot{{position:absolute;top:34px;left:14px;background:#e11d48;color:#fff;font-weight:800;font-size:12px;padding:3px 8px;border-radius:999px;box-shadow:0 2px 4px rgba(0,0,0,.2)}}
.pts{{font-size:12px;font-weight:700;color:#e11d48}} .eff2{{font-size:13px;font-weight:800;color:var(--fg);background:#fef3c7;border-radius:6px;padding:1px 6px;align-self:flex-start}}
@media (prefers-color-scheme:dark){{.eff2{{background:#78350f}}}}
.hotpt{{font-weight:800;background:#ffe4e6;border-radius:6px;padding:2px 4px}}
.gtag{{font-size:11px;color:var(--mut)}}
.ic{{font-size:64px;text-align:center;line-height:1.3;background:#fff7ed;border-radius:8px;padding:10px 0}}
.go.amz{{background:#ff9900;color:#111}} .go.ygo{{background:#d4002a}} .card.yh{{border-color:#ffb3c1}} .card{{min-width:0}} .nm{{font-size:13px;line-height:1.4;display:block;max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .yen{{font-weight:800;color:var(--acc);font-size:16px}}
.rv{{font-size:11px;color:var(--mut)}} .go{{margin-top:auto;font-size:12px;font-weight:700;color:#fff;background:#bf0000;border-radius:6px;text-align:center;padding:5px}}
a.row{{display:flex;gap:10px;align-items:center;color:inherit}} img.th{{width:56px;height:56px;object-fit:contain;background:#fff;border-radius:6px;flex:none;border:1px solid var(--line)}}
@media (max-width:480px){{.cards{{grid-template-columns:1fr 1fr}}}}
.pt{{display:block;font-size:11px;color:var(--acc)}} .low{{font-size:12px;color:var(--acc);margin-left:6px}}
a{{color:inherit}}
</style></head><body><main>
<h1>{esc(cfg['site_title'])}</h1>
<p class=disc>PR｜楽天アフィリエイト・Amazonアソシエイト・バリューコマース（Yahoo!ショッピング）を利用しています。価格・ポイントは{stamp}時点のものです。</p>

<p class=pr>🛒 <a href='sale.html'><b>ブラックフライデー・スーパーSALEの時期の目安と、買う前のチェックリスト</b></a>　📚 <a href='manga/index.html'><b>マンガ情報（無料の期限つき）</b></a>　📅 <a href='manga/new-releases.html'><b>マンガ新刊カレンダー</b></a></p>
{picks_html(picks, yahoo)}
{articles_html()}
{cat_nav(results)}
{''.join(sections)}
{bottom_html}
{books_html}
<p class=meta>最終更新：{stamp}</p>
<p class=disc>Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。</p>
</main></body></html>"""
    idx = SITE / "index.html"
    old = idx.read_text(encoding="utf-8") if idx.exists() else None
    idx.write_text(apply_hub(page, old), encoding="utf-8")  # 見た目（ヘッダー等）を固定


def main():
    global DATA
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="キー無しでダミーデータ実行")
    args = ap.parse_args()

    cfg = load_config(BASE)
    if not args.mock and "YOUR_" in json.dumps(cfg):
        sys.exit("config.json のキーが未設定です。まずは --mock で試してください。")
    for d in (DATA, OUT, SITE):
        d.mkdir(exist_ok=True)
    if args.mock:
        # モックの履歴は本番と混ぜない
        DATA = DATA / "mock"
        DATA.mkdir(exist_ok=True)

    now = datetime.now()
    today, stamp = now.strftime("%Y-%m-%d"), now.strftime("%Y/%m/%d %H:%M")
    api = Rakuten(cfg, mock=args.mock)

    posts = ranking_digest(api, cfg, today)
    posts = refresh_points(api, posts, cfg)
    texts = [compose_post(p, stamp) for p in posts]
    out = OUT / f"posts_{today}.txt"
    out.write_text(("\n\n" + "-" * 30 + "\n\n").join(texts) + "\n", encoding="utf-8")

    sh = load_shown()
    from yahoo import Yahoo
    yh = Yahoo(cfg)
    # トップの商品は3日間同じものを見せる（2026-11-24 坂田さん「全商品3日固定にしようか」）。同じ3日の間は、手動で更新を走らせても入れ替えない。
    _cf = DATA / "top_cache.json"
    _key = f"{datetime.now().toordinal() if BF_ON else rotation_slot()}-{len(cfg['watchlist'])}-r6"   # 項目や選ぶ条件を変えたらすぐ選び直す（条件を変えたら r の数字を上げる）
    try:
        _c = json.loads(_cf.read_text(encoding="utf-8")) if _cf.exists() else {}
    except Exception:
        _c = {}
    if (not args.mock) and _c.get("key") == _key and _c.get("picks") is not None and _c.get("results") is not None:
        picks, results = _c["picks"], _c["results"]
        print("   トップの商品：入れ替えの日まで固定（価格だけ毎日取り直す）")
        refresh_cached_prices(api, results, picks)
        _cf.write_text(json.dumps({**_c, "picks": picks, "results": results}, ensure_ascii=False, default=str), encoding="utf-8")
    else:
        picks = fresh_picks(api, cfg, posts, sh)
        results = price_watch(api, cfg, today, exclude=[p["item_code"] for p in picks], sh=sh, picks_shown=picks, yahoo=yh)
        if not args.mock:
            _cf.write_text(json.dumps({"key": _key, "date": today, "picks": picks, "results": results}, ensure_ascii=False, default=str), encoding="utf-8")
    shown_now = picks + [it for r in results for it in r["items"] + r.get("yahoo", [])]
    _c2 = _c if isinstance(_c, dict) else {}
    if (not args.mock) and _c2.get("key") == _key and _c2.get("furusato") is not None and _c2.get("hotels") is not None:
        furusato, hotels = _c2["furusato"], _c2["hotels"]
    else:
        furusato = furusato_items(api, cfg, sh, shown_now)
        hotels = hotel_items(api, cfg, sh)
        if not args.mock:
            try:
                _full = json.loads(_cf.read_text(encoding="utf-8"))
                _full.update({"furusato": furusato, "hotels": hotels})
                _cf.write_text(json.dumps(_full, ensure_ascii=False, default=str), encoding="utf-8")
            except Exception:
                pass
    # 2026-11-25 坂田さん「物販のふるさと納税はふるさと納税ページへ移籍」：トップ（物販）には出さない（商品は furusato/index.html ← bot/furusato.py）
    # 2026-11-25 坂田さん「ホテル・旅館は一旦非表示」：トップには出さない（hotel_items / cards_section は残してある）
    bottom = ""
    if not args.mock:
        update_articles(api, stamp)
        try:  # 比較記事の「買えるストア」ボタンの値段も毎朝取り直す（2026-12-01）
            import buybox_prices
            buybox_prices.update(SITE, api, yh)
        except Exception as e:
            print("ストアボタンの値段の更新に失敗", e)
    render_site(cfg, results, stamp, picks, kobo_section(api, cfg, today), bottom, yahoo=yh)
    try:  # トップをハブ（セール→マンガ→比較記事→毎朝の最安）にする後処理
        sys.path.insert(0, str(SITE.parent))
        import gen_hub
        gen_hub.run_all()
    except Exception as e:
        print("gen_hub 失敗", e)
    mark_shown(sh, shown_now + furusato + hotels, today)
    save_json(DATA / "shown_items.json", sh)
    queue = build_queue(posts, texts, today, results)

    lines = ["■ 最安値（実質価格）"]
    for r in results:
        if r["items"]:
            flag = " 📉観測史上最安" if r["is_new_low"] else ""
            lines.append(f"・{r['name']}: ¥{r['items'][0]['effective']:,}{flag}")
    (OUT / f"summary_{today}.txt").write_text("\n".join(lines) + "\n\n", encoding="utf-8")

    print(f"① 投稿案 {len(texts)}件 → {out}")
    for q in queue:
        print(f"   {q['time']} 予約: {q['genre']} {q['text'].splitlines()[0][:40]}")
    print(f"③ 最安値ページ → {SITE / 'index.html'}")
    for r in results:
        if r["items"]:
            flag = " 📉最安更新" if r["is_new_low"] else ""
            print(f"   {r['name']}: 実質¥{r['items'][0]['effective']:,}{flag}")


if __name__ == "__main__":
    main()

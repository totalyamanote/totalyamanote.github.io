"""ゲームページ：site/game/（index・機種別・ソフト別）。楽天ブックスゲーム検索APIの事実（題名・機種・発売元・発売日・価格・レビュー・画像）と、
公式サイトの情報をもとに自分の言葉で書いた紹介（data/game_text.json）で作る。説明文の丸写し・体験談の捏造・根拠のない「人気」表現はしない。
購入先：楽天ブックス（アフィリエイトURL）・Amazon（検索結果）・Yahoo!ショッピング（検索結果）。価格は楽天ブックスの表示（取得日つき）。
使い方：python3 tools/fetch_games.py（データ取得）→ python3 gen_game.py"""
import datetime
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
import sys as _s0; _s0.path.insert(0, str(HERE / "tools"))
sys.path.insert(0, str(HERE))
import gen_hub as gh  # noqa: E402

esc = html.escape
OUT = HERE / "site" / "game"
SEL = json.loads((HERE / "data" / "game_selected.json").read_text(encoding="utf-8"))
try:
    TXT = json.loads((HERE / "data" / "game_text.json").read_text(encoding="utf-8"))
except Exception:
    TXT = {}
HW = {"ps5": ("PlayStation 5", "ps5.html", "PS5", "#1d4ed8"), "switch2": ("Nintendo Switch 2", "switch2.html", "Switch 2", "#e60012"), "switch": ("Nintendo Switch", "switch.html", "Switch", "#c2410c")}
TODAY = datetime.date.fromisoformat(max((x["checked"] for x in SEL), default=datetime.date.today().isoformat()))
try:
    AMZ = json.loads((HERE / "data" / "game_amazon.json").read_text(encoding="utf-8"))
except Exception:
    AMZ = {}
try:
    SUM = json.loads((HERE / "data" / "game_reviewsum.json").read_text(encoding="utf-8"))   # tools/review_sum.py が作る
except Exception:
    SUM = {}
for _x in SEL:   # 星と件数は楽天（全店）＋Yahoo!ショッピング（全店）の合計。Amazonの星は規約で使わない（2026-11-26 持ち主）
    _a = SUM.get(_x["slug"]) or {}
    _x["rating"], _x["reviews"], _x["rsrc"] = float(_a.get("rating") or 0), int(_a.get("count") or 0), "楽天・Yahoo!の合計"
    _x["asin"] = (AMZ.get(_x["slug"]) or {}).get("asin")
try:
    GEO_KW = json.loads((HERE / "data" / "game_geo_kw.json").read_text(encoding="utf-8"))   # ゲオの検索ワード（ソフトごとに点検して決めたもの）
except Exception:
    GEO_KW = {}
try:
    REV = json.loads((HERE / "data" / "game_reviews.json").read_text(encoding="utf-8"))
except Exception:
    REV = {}
try:
    RANK = json.loads((HERE / "data" / "game_rank.json").read_text(encoding="utf-8"))
except Exception:
    RANK = {"rank": {}}
try:
    CHARS = json.loads((HERE / "data" / "game_chars.json").read_text(encoding="utf-8"))
except Exception:
    CHARS = {}
try:
    YAHOO = json.loads((HERE / "data" / "game_yahoo.json").read_text(encoding="utf-8"))
except Exception:
    YAHOO = {}
GAMES = [x for x in SEL if x["slug"] in TXT   # 紹介文ができたソフトだけ載せる（薄いページは出さない）
         and any(c.get("img") for c in (CHARS.get(x["slug"]) or {}).get("characters", []))]   # 顔の画像があるソフトだけ（2026-12-01 持ち主「ルール化」）
for _x in SEL:
    if _x["slug"] in TXT and _x not in GAMES:
        print("顔の画像が無いのでページを出さない：", _x["title"][:30])

CSS = ("<style id=gcss>.gcrop{display:block;position:relative;overflow:hidden;max-width:100%}.gcrop img{position:absolute;display:block;max-width:none!important;max-height:none!important;height:auto!important}.gcrop.h{width:150px;max-width:40%;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.35)}.gc .im .gcrop{width:100%;height:auto}.goff{font-size:11px;margin:6px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--mut,#665d55)}.goff a{overflow-wrap:normal!important;color:inherit}main a,main td,main th,main p,main li{overflow-wrap:anywhere}.gt{table-layout:fixed}.gt td{word-break:break-all}.gtop{position:sticky;top:0;z-index:10;margin:0 -16px;padding:8px 16px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px 14px;background:rgba(255,255,255,.95);border-bottom:1px solid var(--line,#e7e5e4)}"
       "@media (prefers-color-scheme:dark){.gtop{background:rgba(28,25,23,.95)}}.glogo{display:flex;align-items:center;gap:10px;text-decoration:none;color:inherit;font-weight:900;font-size:19px}.glogo small{display:block;font-size:10px;letter-spacing:.14em;color:var(--mut,#665d55);font-weight:800;line-height:1}"
       ".glinks{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.glinks a{font-size:13px;font-weight:800;text-decoration:none;color:inherit}.glinks a.mb{background:#be123c;color:#fff;border-radius:99px;padding:6px 12px}.glinks a.vb{background:#7c3aed;color:#fff;border-radius:99px;padding:6px 12px}"
       ".ghero{margin:0 -16px 16px;padding:20px 18px;color:#fff;background:linear-gradient(135deg,var(--g1,#0f172a),var(--g2,#2563eb))}.ghero .wrap{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;max-width:860px;margin:0 auto}"
       ".ghero img{width:150px;max-width:40%;border-radius:8px;background:#fff;box-shadow:0 6px 18px rgba(0,0,0,.35)}.ghero .t{flex:1;min-width:200px}.ghero h1{margin:4px 0 6px;font-size:22px;line-height:1.4}.gk{font-size:12px;font-weight:800;opacity:.9;letter-spacing:.06em}"
       ".gb{display:inline-block;background:rgba(255,255,255,.2);border-radius:99px;padding:3px 11px;font-size:12px;font-weight:800;margin:0 6px 6px 0}.gstar{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px;font-size:30px;line-height:1.2}.gstar .s{color:#fbbf24;letter-spacing:1px;font-size:22px}.gstar small{flex-basis:100%;font-size:13px;margin:0;opacity:.9}"
       ".gbuy{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:10px 14px;margin:14px 0}.gbuy h2{margin-top:0}.gbs{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}"
       ".gbs a{display:inline-flex;flex-direction:column;align-items:flex-start;padding:6px 12px;border-radius:8px;font-weight:700;font-size:13px;line-height:1.35;text-decoration:none;color:#fff!important}.gbs a small{font-size:11px;font-weight:500;opacity:.9}"
       ".gbs .g{background:#64748b}.gbs .r{background:#9f1239}.gbs .a{background:#b45309}.gbs .y{background:#be123c}"
       ".gbs a.gap{margin-left:auto}"
       ".gsyn{font-size:16px;line-height:2}.gsyn p{margin:0 0 2px}.gsyn p.l{font-weight:800;font-size:17px}"
       ".gg{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:10px 0 18px}@media (max-width:900px){.gg{grid-template-columns:repeat(4,1fr)}}@media (max-width:700px){.gg{grid-template-columns:repeat(3,1fr);gap:8px}}@media (max-width:480px){.gg{grid-template-columns:repeat(2,1fr)}}"
       ".gc{display:flex;flex-direction:column;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;overflow:hidden;text-decoration:none;color:inherit}.gc .im{aspect-ratio:1/1;background:#f4f4f5;display:flex;align-items:center;justify-content:center}.gc .im img{max-width:100%;max-height:100%;object-fit:contain}"
       ".gc .n{font-size:13px;font-weight:800;line-height:1.5;padding:8px 10px 0}.gc .m{font-size:12px;color:var(--mut,#665d55);padding:2px 10px}.gc .st{font-size:12px;padding:0 10px 4px;font-weight:400}.gc .st i{font-style:normal;color:#f59e0b}.gc .pr{font-size:15px;font-weight:400;color:#000;letter-spacing:.02em;padding:0 10px 4px}.gc .go{font-size:12px;color:#c2410c;font-weight:800;padding:0 10px 10px}"
       ".gh2{font-size:18px;margin:22px 0 4px;padding-left:10px;border-left:5px solid #2563eb}.gt{width:100%;border-collapse:collapse}.gt th{text-align:left;width:7.5em;padding:6px 8px;font-size:13px;color:var(--mut,#665d55);vertical-align:top}.gt td{padding:6px 8px;font-size:14px}.gt tr{border-top:1px solid var(--line,#e7e5e4)}"
       ".gstar2{font-size:34px;line-height:1.2}.gstar2 .s{color:#f59e0b;letter-spacing:2px;font-size:28px}.gstar2 b{margin-left:8px}.gstar2 .mx{font-size:16px;opacity:.7;margin-left:4px}.gsrc{font-size:13px;opacity:.7;margin:0 0 10px}.gtagb{display:inline-block;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:99px;padding:3px 12px;font-size:13px;margin:0 6px 6px 0}.gh3{font-size:15px;margin:14px 0 4px}.grv{margin:8px 0;padding:10px 14px;border-radius:10px;background:rgba(127,127,127,.08)}.grv b{display:block;font-size:15px}.grv p{margin:4px 0;font-size:15px;line-height:1.8}.grn{font-size:12px;opacity:.7}.chips2{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 10px}.chips2 a{background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:99px;padding:5px 13px;font-weight:800;font-size:13px;text-decoration:none;color:var(--fg,#1c1917)}.gc.rk{position:relative}.rkn{position:absolute;top:6px;left:6px;z-index:2;background:#f59e0b;color:#111;font-weight:900;font-size:16px;min-width:28px;height:28px;border-radius:99px;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 4px rgba(0,0,0,.3)}.gchs{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}.gch{min-width:0;overflow-wrap:anywhere;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:10px;text-align:center}.gch img{width:100%;max-width:160px;height:160px;object-fit:contain;background:#f4f4f5;border-radius:10px;display:block;margin:0 auto 6px}.gch b{display:block;font-size:15px}.gcr{display:block;font-size:10px;opacity:.7;margin-bottom:4px}.grl{display:block;font-size:13px;line-height:1.6;margin-top:2px}.gp{font-size:12px;background:#111;color:#fff;padding:5px 16px;margin:0 -16px 6px}.gc2{display:flex;flex-direction:column;min-width:0;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;overflow:hidden}.gc2>.gc{border:0;border-radius:0;flex:1}.gcb{display:flex;gap:4px;flex-wrap:wrap;padding:0 8px 8px}.gcb a{flex:1 1 auto;min-width:0;text-align:center;text-decoration:none;color:#fff!important;font-weight:900;font-size:11.5px;line-height:1.3;border-radius:99px;padding:6px 4px;white-space:nowrap}.gcb a.r{background:#bf0000}.gcb a.y{background:#e8590c}.gcb a.a{background:#92400e}</style>")


def big(u):
    return (u or "").replace("_ex=200x200", "_ex=400x400").replace("_ex=120x120", "_ex=400x400")


def stars(r):
    n = max(0, min(5, round(r)))
    return "★" * n + "☆" * (5 - n)


try:
    _BB = json.loads((HERE / "data" / "game_img_bbox.json").read_text(encoding="utf-8"))
except Exception:
    _BB = {}


def pkg_img(x, src, alt, hero=False):
    """パッケージ画像。白い余白が大きい画像（GTA VIなど）は、箱の部分だけを切り出して表示する（見た目は他の画像と同じ大きさになる）。"""
    b = _BB.get(x["slug"])
    if b and b.get("fill", 1) < (0.7 if hero else 0.8):
        x0, y0, x1, y1 = b["bbox"]
        dx, dy = x1 - x0, y1 - y0
        asp = (dx * b["size"][0]) / (dy * b["size"][1])
        cls = "gcrop h" if hero else "gcrop"
        # 切り抜く写真は loading=lazy を付けない。iPhoneのブラウザは、読み込む前の高さがゼロの遅延画像をいつまでも読まないことがある（2026-12-04 GTA VIで発生）。
        # width/height を書いて、読み込む前から高さが出るようにする。
        return (f"<span class='{cls}' style='aspect-ratio:{asp:.4f}'><img src='{esc(src)}' alt='{esc(alt)}' width={b['size'][0]} height={b['size'][1]} "
                f"style='width:{100 / dx:.2f}%;left:-{x0 / dx * 100:.2f}%;top:-{y0 / dy * 100:.2f}%'></span>")
    return f"<img src='{esc(src)}' alt='{esc(alt)}'" + ("" if hero else " loading=lazy") + (" width=150" if hero else "") + ">"


def checked(x):
    """そのソフトの価格を実際に確かめた日（2026-11-28：取り直せなかったソフトに今日の日付を付けない）。"""
    return datetime.date.fromisoformat(x["checked"]) if x.get("checked") else TODAY


def ymd(s):
    m = re.match(r"(\d+)年(\d+)月(\d+)日", s or "")
    return f"{int(m.group(1))}年{int(m.group(2))}月{int(m.group(3))}日" if m else (s or "")


def gheader(up):
    """全ページ共通のメニュー（物販サイトと同じ形式）＋ゲームの中の小さなメニュー。up＝サイトのルートへの相対。"""
    return "<!--hdr-->" + gh.HDR_CSS + gh.header(up) + "<!--/hdr-->"


def short(t):
    t = re.sub(r"\s*(PS5版|Nintendo Switch ?2? ?Edition|Switch ?2 ?Edition|Nintendo Switch 2|Nintendo Switch版?)\s*$", "", t).strip()
    t = re.sub(r"\s*(PS5版|Nintendo Switch ?2? ?Edition|Nintendo Switch 2|Nintendo Switch版?)\s*$", "", t).strip()
    return t


def geo_kw(t):
    """ゲオの検索ワード：版・サブタイトル・記号を落として、先頭の2語まで（長い題名だと検索に合わず0件になるため）。"""
    t = re.split(r"[:：〜～＋+]", t)[0]
    t = re.sub(r"\s*(Nintendo Switch ?2? ?Edition|Switch ?2版|PS5版|Z version).*$", "", t).strip()
    return " ".join(t.split()[:2])[:24] or t[:24]


def geo_link(q):
    """ゲオオンラインストア（A8.net・提携完了）の検索結果へ。a8mat はA8管理画面の素材001のもの（2026-11-25確認：a8ejpredirect でゲオの任意ページへ飛ぶ）。"""
    import urllib.parse as up
    # ゲオの検索は Shift_JIS（cp932）のパーセントエンコードで受ける（UTF-8だと文字化けして別の検索になる）。2026-11-25 リンク点検で発見。
    kw = up.quote(q.encode("cp932", errors="ignore"), safe="")
    return ("https://px.a8.net/svt/ejp?a8mat=4BGK83+E39C6Q+4J34+5YJRM&a8ejpredirect="
            + up.quote("https://ec.geo-online.co.jp/shop/goods/search.aspx?search=x&keyword=" + kw, safe=""))


def amazon_btn(x, q):
    if x.get("asin"):
        return f"<a class=a href='https://www.amazon.co.jp/dp/{x['asin']}?tag={gh._CFG.get('amazon_tag', '')}' rel='sponsored nofollow noopener' target=_blank>Amazon<small>商品ページへ</small></a>"
    return f"<a class=a href='{esc(gh.amazon_search(q))}' rel='sponsored nofollow noopener' target=_blank>Amazon<small>検索結果へ</small></a>"


def yahoo_btn(x, q):
    y = YAHOO.get(x["jan"])
    if y and y.get("price"):
        d = y.get("date", "")[5:].replace("-", "/").lstrip("0")
        return f"<a class=y href='{esc(y['url'])}' rel='sponsored nofollow noopener' target=_blank>Yahoo!ショッピング<small>{int(y['price']):,}円〜（{esc(d)}時点）</small></a>"
    return f"<a class=y href='{esc(gh.yahoo_search(q))}' rel='sponsored nofollow noopener' target=_blank>Yahoo!ショッピング<small>検索結果へ</small></a>"


def links(x):
    """買えるお店のボタン：価格を出せるお店（楽天・Yahoo!）を左、価格を出せないお店（Amazon・ゲオ）を右に（2026-11-25 持ち主）。"""
    q = short(x["title"]) + " " + {"ps5": "PS5", "switch2": "Switch 2", "switch": "Switch"}[x["hw"]]
    y = YAHOO.get(x["jan"])
    items = [
        (True, f"<a class=r href='{esc(x['url'])}' rel='sponsored nofollow noopener' target=_blank>{esc(x.get('rlabel') or '楽天ブックス')}<small>{x['price']:,}円（{checked(x).month}/{checked(x).day}時点）</small></a>"),
        (bool(y and y.get("price")), yahoo_btn(x, q)),
        (False, amazon_btn(x, q)),
        (False, "" if GEO_KW.get(x['slug']) == "" else f"<a class=g href='{esc(geo_link(GEO_KW.get(x['slug']) or geo_kw(short(x['title']))))}' rel='sponsored nofollow noopener' target=_blank>ゲオ<small>検索結果へ</small></a>"),   # 検索が0件のソフトは game_geo_kw.json を "" にしてボタンを出さない（2026-11-28）
    ]
    items.sort(key=lambda t: not t[0])
    out, first = [], True
    for hp, h in items:
        if not hp and first:
            first = False
        out.append(h)
    return "".join(out)


def low_price(x):
    y = (YAHOO.get(x['jan']) or {}).get('price')
    return min(x['price'], y) if y else x['price']


def card(x, up="../"):
    t = TXT[x["slug"]]
    st = f"<div class=st><i>★</i>{x['rating']:.2f}<small style='font-weight:400'>（{x['reviews']:,}件）</small></div>" if x["reviews"] else ""
    return (f"<a class=gc href='{up}w/{x['slug']}.html'><div class=im>{pkg_img(x, big(x['image']), short(x['title']) + '（パッケージ）')}</div>"
            f"<div class=n>{esc(short(x['title']))}</div><div class=m>{HW[x['hw']][2]}｜{esc(ymd(x['sales_date']))}</div>{st}<div class=pr>¥{low_price(x):,}</div><div class=go>くわしく見る ›</div></a>")


def buy_card(x, up=""):
    """一覧用：カード（詳細ページへ）の下に、そのまま買えるボタン（楽天・Yahoo!・Amazon）を付ける（2026-12-18 一覧から買うボタンが押されていなかった）。
    <a>の中に<a>は置けないので、外側をdivにする。Amazonの星・価格は出さない。"""
    y = YAHOO.get(x["jan"])
    btn = f"<a class=r href='{esc(x['url'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(short(x['title']))}を楽天で買う'>楽天</a>"
    if y and y.get("price") and y.get("url"):
        btn += f"<a class=y href='{esc(y['url'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(short(x['title']))}をYahoo!で買う'>Yahoo!</a>"
    if x.get("asin"):
        btn += f"<a class=a href='https://www.amazon.co.jp/dp/{x['asin']}?tag={gh._CFG.get('amazon_tag', '')}' rel='sponsored nofollow noopener' target=_blank aria-label='{esc(short(x['title']))}をAmazonで見る'>Amazon</a>"
    return f"<div class=gc2>{card(x, up)}<div class=gcb>{btn}</div></div>"


def score_key(x):
    """一覧の並び：評価（★）とレビュー件数が多い順。★1.00・1件のように件数が少ないものが先頭に来ないよう、20件ぶんの平均点(4.2)で割り引く。"""
    n, r = x["reviews"], x["rating"] if x["reviews"] else 0
    return (-(r * n + 4.2 * 20) / (n + 20), -n)


def page(rel, depth, title, desc, body, ld_extra=None, crumbs=()):
    up = "../" * (depth + 1)
    url = gh.BASE + "game/" + rel
    bcl = [{"@type": "ListItem", "position": 1, "name": "トップ", "item": gh.BASE}, {"@type": "ListItem", "position": 2, "name": "やまのて ゲーム", "item": gh.BASE + "game/index.html"}]
    for i, (n, u) in enumerate(crumbs, 3):
        bcl.append({"@type": "ListItem", "position": i, "name": n, "item": u})
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": bcl}
    og = gh.BASE + "img/brand/x_header.png"
    head = (f"<!doctype html><html lang=ja><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)}</title>"
            f"<meta name=description content='{esc(desc)}'><link rel=canonical href='{url}'><meta property=og:type content=article><meta property=og:title content=\"{esc(title)}\">"
            f"<meta property=og:description content=\"{esc(desc)}\"><meta property=og:url content='{url}'><meta property=og:image content='{og}'><meta name=twitter:card content=summary_large_image>"
            f"{gh.STATIC_CSS}{gh.jsonld(bc)}{ld_extra or ''}</head>")
    crumb_html = "".join(f" › {esc(n)}" for n, _u in crumbs)
    full = (head + f"<body><main>{CSS}{gheader(up)}<p class=gp>PR｜このページはアフィリエイト広告（楽天アフィリエイト・Amazonアソシエイト・バリューコマース・A8.net）を利用しています。</p>"
            f"<nav class=bc aria-label='パンくず' style='font-size:12px;color:#665d55;margin:6px 0 4px'><a href='{up}index.html'>トップ</a> › <a href='{up}game/index.html'>やまのて ゲーム</a>{crumb_html}</nav>"
            f"{body}"
            f"<p class=note style='font-size:12px'>価格・発売日は、楽天ブックス（ゲーム検索API）の{TODAY.year}年{TODAY.month}月{TODAY.day}日時点の表示です（取り直せなかったソフトは、ボタンに書いた日の価格）。価格や在庫は変わります。購入前に各店のページで確認してください。"
            f"ゲオのボタンは検索結果へのリンクです（同じ商品が見つからない場合があります）。Yahoo!ショッピングの価格は新品の最安（公式APIで取得）です。星の評価・件数は、楽天市場とYahoo!ショッピングの各店のレビューを足した値です（件数で重みをつけた平均。件数が少ない作品は参考程度にしてください）。パッケージ画像は楽天ブックスの商品情報です。紹介文は公式サイトの情報をもとに当サイトの言葉でまとめました。</p>"
            f"<p class=note style='margin:16px 0 4px'><b>やまのて ゲーム</b>　<a href='{up}game/index.html'>ソフト一覧</a>　<a href='{up}game/ps5.html'>PS5</a>　<a href='{up}game/switch2.html'>Switch 2</a>　<a href='{up}game/switch.html'>Switch</a></p>"
            f"{gh.footer(up)}</main></body></html>")
    out = OUT / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(full, encoding="utf-8")


_PUB_F = HERE / "data" / "game_added.json"
try:
    _PUB = json.loads(_PUB_F.read_text(encoding="utf-8"))
except Exception:
    _PUB = {}


def _pub(slug):
    """ページを最初に公開した日（記事の datePublished）。初回に今日の日付を記録して、以後は変えない。"""
    if slug not in _PUB:
        _PUB[slug] = datetime.date.today().isoformat()
        _PUB_F.write_text(json.dumps(_PUB, ensure_ascii=False, indent=1), encoding="utf-8")
    return _PUB[slug]


def _ymd_int(sd):
    m = re.match(r"(\d+)年(\d+)月(\d+)日", sd or "")
    return int(m.group(1)) * 10000 + int(m.group(2)) * 100 + int(m.group(3)) if m else 0


def fresh_key(x):
    """並び：最新作を先に。そのなかでも『いま人気（ランキングに入っている）』ソフトを優先（2026-11-25 持ち主「最新作で人気があるものを優先」）。
    ①ランキングに入っている新作（発売日の新しい順）→ ②その他（発売日の新しい順）。"""
    try:
        pop = x["slug"] in json.loads((HERE / "data" / "game_rank_multi.json").read_text(encoding="utf-8")).get("entries", {})
    except Exception:
        pop = False
    return (0 if pop else 1, -_ymd_int(x["sales_date"]), -x["reviews"])


CHARS_TEXT_CSS = ("<style>.gcht{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,330px),1fr));gap:10px;margin:10px 0}"
                  ".gct{display:flex;gap:12px;min-width:0;overflow-wrap:anywhere;background:var(--card,#fff);border:1px solid var(--line,#e7e5e4);border-radius:12px;padding:12px}"
                  ".gct i{flex:none;width:46px;height:46px;border-radius:99px;color:#fff;font-style:normal;font-weight:900;font-size:20px;display:flex;align-items:center;justify-content:center}"
                  ".gct div{min-width:0}.gct b{font-size:15px;line-height:1.5}.gct em{display:inline-block;font-style:normal;font-size:11px;font-weight:800;border:1px solid var(--line,#e7e5e4);border-radius:99px;padding:0 8px;margin-left:6px;vertical-align:1px}"
                  ".gct p{margin:4px 0 0;font-size:14px;line-height:1.7}.gct small{display:block;font-size:12px;opacity:.7;margin-top:2px}.gcsrc{font-size:12px;opacity:.75;margin:6px 0}</style>")


def chars_video(entry):
    """公式の紹介映像（公式チャンネルの埋め込み）。"""
    v = entry.get("video")
    if not v:
        return ""
    return (f"<div style='aspect-ratio:16/9;max-width:100%;margin:10px 0 4px;border-radius:12px;overflow:hidden;background:#000'>"
            f"<iframe src='https://www.youtube-nocookie.com/embed/{esc(v['id'])}' title='{esc(v['title'])}' loading=lazy referrerpolicy='strict-origin-when-cross-origin' allow='encrypted-media; picture-in-picture; fullscreen' allowfullscreen style='width:100%;height:100%;border:0'></iframe></div>"
            f"<p class=gcsrc>映像：<a href='https://www.youtube.com/watch?v={esc(v['id'])}' rel='nofollow noopener' target=_blank>{esc(v['title'])}</a>（Nintendo 公式チャンネル）</p>")


def chars_text(entry, col):
    """画像なしのキャラクター紹介（名前・役割・声・出どころ）。"""
    cs = [c for c in entry.get("characters", []) if c.get("name") and c.get("role")]
    if not cs:
        return ""
    cards = ""
    for c in cs[:10]:
        tag = f"<em>{esc(c['tag'])}</em>" if c.get("tag") else ""
        cv = f"<small>声：{esc(c['cv'])}</small>" if c.get("cv") else ""
        card_ = f"<div class=gct><i aria-hidden=true style='background:{col}'>{esc(c['name'][0])}</i><div><b>{esc(c['name'])}</b>{tag}<p>{esc(c['role'])}</p>{cv}</div></div>"
        cards += card_
    note = f"<p>{esc(entry['note'])}</p>" if entry.get("note") else ""
    after = f"<p>{esc(entry['after'])}</p>" if entry.get("after") else ""
    src = (f"<p class=gcsrc>参考：<a href='{esc(entry['source'])}' rel='nofollow noopener' target=_blank>{esc(entry.get('source_name') or '公式サイト')}</a>（紹介文は当サイトの言葉でまとめています）</p>" if entry.get("source") else "")
    body = f"{chars_video(entry)}<div class=gcht>{cards}</div>"
    return f"{CHARS_TEXT_CSS}<h2 class=gh2>登場キャラクター</h2>{note}{body}{after}{src}"


def chars_block(x):
    """登場キャラクター（公式のキャラクター画像・名前・役割の一言）。出典つき。
    画像を載せられるソフトは画像つき。転載できる画像が無いソフトは、頭文字の丸と文章で載せる（2026-11-30 持ち主「キャラ記載ないの、調査 記載しといて」）。"""
    entry = CHARS.get(x["slug"]) or {}
    cs = [c for c in entry.get("characters", []) if c.get("img") and c.get("name")]
    if not cs:
        return chars_text(entry, HW[x["hw"]][3])
    cards = ""
    for c in cs[:10]:
        sub = "".join(f"<span class=grl style='opacity:.7;font-size:12px'>{esc(t)}</span>" for t in (c.get("tag"), f"声：{c['cv']}" if c.get("cv") else "") if t)
        cards += (f"<div class=gch><img src='../../{esc(c['img'])}' alt='{esc(c['name'])}（公式キャラクター画像）' loading=lazy width=160 height=160>"
                  f"<span class=gcr>出典：{esc(c.get('credit') or '公式サイト')}</span><b>{esc(c['name'])}</b>" + (f"<span class=grl>{esc(c.get('role',''))}</span>" if c.get("role") else "") + sub + "</div>")
    note = f"<p>{esc(entry['note'])}</p>" if entry.get("note") else ""
    after = f"<p>{esc(entry['after'])}</p>" if entry.get("after") else ""
    src = (f"<p style='font-size:12px;opacity:.75;margin:6px 0'>参考：<a href='{esc(entry['source'])}' rel='nofollow noopener' target=_blank>{esc(entry.get('source_name') or '公式サイト')}</a>（紹介文は当サイトの言葉でまとめています）</p>" if entry.get("source") else "")
    vid = chars_video(entry).replace("class=gcsrc", "style='font-size:12px;opacity:.75;margin:6px 0 10px'")
    return f"<h2 class=gh2>登場キャラクター</h2>{note}{vid}<div class=gchs>{cards}</div>{after}{src}"


def review_block(x):
    """レビュー情報（基本情報の下）：星・件数・出どころ＋タグ＋トップコメント（ネタバレなし・長所のみ）（2026-11-25 持ち主）"""
    if x["reviews"] < 1:
        return ""
    r = REV.get(x["slug"]) or {}
    tags = "".join(f"<span class=gtagb>＃{esc(t)}</span>" for t in (r.get("tags") or [])[:5])
    cards = "".join(f"<div class=grv><b>「{esc(c['h'])}」</b><p>{esc(c['b'])}</p>" + (f"<span class=grn>参考になった {int(c['n']):,}人</span>" if c.get("n") else "") + "</div>" for c in (r.get("top") or [])[:3])
    top = (f"<h3 class=gh3>トップコメント</h3>{cards}") if cards else ""
    return (f"<h2 class=gh2>レビュー情報</h2><div class=box><div class=gstar2><span class=s aria-hidden=true>{stars(x['rating'])}</span><b>{x['rating']:.1f}</b><span class=mx>/ 5</span></div>"
            f"<div class=gsrc>{esc(x['rsrc'])}・{x['reviews']:,}件・{TODAY.year}-{TODAY.month:02d}-{TODAY.day:02d}時点</div>" + (f"<div>{tags}</div>" if tags else "") + "</div>" + top)


def work(x):
    t = TXT[x["slug"]]
    nm = short(x["title"])
    hwn, _hf, hs, col = HW[x["hw"]]
    # 題名に答え（発売日）を入れる（2026-12-04）。検索で押されていた作品（GTA VI）は変えない
    base = (f"（{hs}）の発売日・価格・評価｜やまのて ゲーム" if x["slug"] == "g-4571304479312"
            else f"（{hs}）の発売日は{ymd(x['sales_date'])}｜価格・評価｜やまのて ゲーム")
    _n = nm
    if len(_n + base) > 50:
        base = base.replace("｜やまのて ゲーム", "")   # 長いときは先にサイト名を外し、ソフト名は切らない（2026-11-30「Nintendo Switch」で切れた）
    if len(_n + base) > 50:
        base = base.replace("｜価格・評価", "")   # ソフト名を切る前に後ろの言葉を外す（2026-12-25）
    while len(_n + base) > 50 and " " in _n:
        _n = _n.rsplit(" ", 1)[0]          # 長い題名は単語の途中で切らず、後ろの語から外す
    if len(_n + base) > 50:
        _n = _n[:max(8, 50 - len(base))]
    title = _n + base
    one = t.get("one", "")
    rs = (f"{x['rsrc']}の評価は★{x['rating']:.1f}（{x['reviews']:,}件）。" if x["reviews"] >= 1 else "")
    desc = f"{nm}（{hwn}）は{ymd(x['sales_date'])}発売。{x.get('rlabel') or '楽天ブックス'}で{x['price']:,}円（{checked(x).month}/{checked(x).day}時点）。{rs}{one}"
    if len(desc) > 120:
        desc = f"{nm}（{hwn}）は{ymd(x['sales_date'])}発売。{x.get('rlabel') or '楽天ブックス'}で{x['price']:,}円（{checked(x).month}/{checked(x).day}時点）。{rs}"
    if len(desc) < 80:
        desc += f"発売元は{x['label']}。買えるお店（楽天・Amazon・Yahoo!ショッピング・ゲオ）を並べています。"
    desc = desc[:120]
    rate = (f"<div class=gstar><span class=s aria-hidden=true>{stars(x['rating'])}</span><b>{x['rating']:.2f}</b><small>{x['rsrc']}・{x['reviews']:,}件</small></div>" if x["reviews"] >= 1 else "")
    hero = (f"<div class='ghero hw{x['hw']}' style='--g2:{col}'><div class=wrap>{pkg_img(x, big(x['image']).replace('_ex=400x400', '_ex=600x600'), nm + '（パッケージ）', True)}<div class=t><span class=gk>{esc(hwn)}</span><h1>{esc(nm)}</h1>"
            f"<div><span class=gb>{esc(hs)}</span><span class=gb>{esc(ymd(x['sales_date']))}発売</span><span class=gb>{esc(x['label'])}</span></div>{rate}</div></div></div>")
    buy = f"<div class=gbuy id=buy><h2>買えるお店</h2><div class=gbs>{links(x)}</div></div>"
    lines = "".join(f"<p>{esc(s)}</p>" for s in t.get("lines", [])[:2])
    syn = f"<div class=gsyn><p class=l>{esc(one)}</p>{lines}</div>"
    rows = [("対応機種", hwn), ("発売元", x["label"]), ("発売日", ymd(x["sales_date"])), ("ジャンル", t.get("genre")), ("プレイ人数", t.get("players")), ("対象年齢", t.get("cero")),
            ((x.get("rlabel") or "楽天ブックス") + "の価格", f"{x['price']:,}円（税込・{checked(x).month}/{checked(x).day}時点）"), ("JANコード", x["jan"])]
    table = "".join(f"<tr><th>{k}</th><td>{esc(str(v))}</td></tr>" for k, v in rows if v)
    off = f"<p class=goff>公式サイト：<a href='{esc(t['official'])}' rel='nofollow noopener' target=_blank>{esc(re.sub(r'^https?://', '', t['official'])[:60])}</a></p>" if t.get("official") else ""
    _lst = sorted([y for y in GAMES if y["hw"] == x["hw"]], key=fresh_key)
    _i = next((k for k, y in enumerate(_lst) if y["slug"] == x["slug"]), 0)
    same, _seen = [], {x["slug"]}
    for _k in (1, -1, 2, -2, 3, -3, 4, -4):   # 並びの近いソフトを前後から（どのページにも内部リンクが均等に集まるように）
        _y = _lst[(_i + _k) % len(_lst)] if _lst else None
        if _y and _y["slug"] not in _seen:
            same.append(_y); _seen.add(_y["slug"])
        if len(same) >= 6:
            break
    rel_html = (f"<h2 class=gh2>同じ{esc(hs)}のソフト</h2><div class=gg>{''.join(card(y, '../') for y in same)}</div>" if same else "")
    qa = [(f"{nm}は何で遊べる？", f"{hwn}用のソフトです（{checked(x).year}年{checked(x).month}月{checked(x).day}日時点の楽天ブックスの表示）。"),
          (f"{nm}の発売日は？", f"{ymd(x['sales_date'])}です。"),
          (f"{nm}はどこで買える？", "楽天ブックス・Amazon・Yahoo!ショッピングなどで、パッケージ版が買えます。上の「買えるお店」から、それぞれのページへ進めます。価格は店や日によって変わるため、買う前に見比べてください。")]
    faq = "<h2 class=gh2>よくある質問</h2>" + "".join(f"<div class=box style='margin:8px 0'><p style='margin:0'><b>Q. {esc(q)}</b></p><p style='margin:6px 0 0'>A. {esc(a)}</p></div>" for q, a in qa)
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "url": gh.BASE + f"game/w/{x['slug']}.html", "inLanguage": "ja", "dateModified": TODAY.isoformat(), "datePublished": _pub(x["slug"]),
          "image": big(x["image"]), "author": {"@type": "Person", "name": "やまのて管理人", "url": gh.BASE + "about.html"},
          "publisher": {"@type": "Organization", "name": "やまのて", "logo": {"@type": "ImageObject", "url": gh.BASE + "img/brand/logo_400.png"}}}
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    vg = {"@context": "https://schema.org", "@type": "VideoGame", "name": nm, "description": desc, "gamePlatform": hwn, "url": gh.BASE + f"game/w/{x['slug']}.html", "image": big(x["image"]),
          "publisher": {"@type": "Organization", "name": x["label"]}, "datePublished": re.sub(r"(\d+)年(\d+)月(\d+)日", lambda m: f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", x["sales_date"] or "") or None}
    if not vg.get("datePublished"):
        vg.pop("datePublished", None)
    if t.get("genre"):
        vg["genre"] = t["genre"]
    body = hero + buy + syn + f"<h2 class=gh2>基本情報</h2><div class=box><table class=gt>{table}</table></div>{off}{chars_block(x)}{review_block(x)}{rel_html}"
    page(f"w/{x['slug']}.html", 1, title, desc, body, gh.jsonld(ld) + gh.jsonld(vg), crumbs=((hs, gh.BASE + f"game/{HW[x['hw']][1]}"), (nm, gh.BASE + f"game/w/{x['slug']}.html")))


def itemlist(xs):
    return gh.jsonld({"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": short(x["title"]), "url": gh.BASE + f"game/w/{x['slug']}.html"} for i, x in enumerate(xs, 1)]})


def hw_summary(xs):
    """一覧の一番上の「ひと目で分かる」まとめ（2026-12-04 持ち主「サイト 全ページ」）。データにある事実だけ。"""
    now = int(datetime.date.today().strftime("%Y%m%d"))
    link = lambda x: f"<a href='w/{x['slug']}.html'>{esc(short(x['title']))}</a>"
    lis = []
    soon = sorted((x for x in xs if _ymd_int(x["sales_date"]) > now), key=lambda x: _ymd_int(x["sales_date"]))
    done = sorted((x for x in xs if 0 < _ymd_int(x["sales_date"]) <= now), key=lambda x: -_ymd_int(x["sales_date"]))
    if soon:
        lis.append(f"次に発売：{link(soon[0])}（{esc(ymd(soon[0]['sales_date']))}）")
    if done:
        lis.append(f"いちばん新しい発売済み：{link(done[0])}（{esc(ymd(done[0]['sales_date']))}）")
    rv = [x for x in xs if x["reviews"]]
    if rv:
        m = max(rv, key=lambda x: x["reviews"])
        lis.append(f"レビューがいちばん多い：{link(m)}（★{m['rating']:.2f}・{m['reviews']:,}件）")
    pr = [low_price(x) for x in xs]
    if pr:
        lis.append(f"価格は¥{min(pr):,}〜¥{max(pr):,}（{TODAY.month}/{TODAY.day}時点）")
    return ("<div style='border:1px solid var(--line,#e7e5e4);border-radius:12px;background:var(--card,#fff);padding:8px 14px;margin:8px 0 12px'>"
            "<ul style='margin:0;padding-left:18px;font-size:14px;line-height:1.9;overflow-wrap:anywhere'>" + "".join(f"<li>{s}</li>" for s in lis) + "</ul></div>")


def hw_page(key):
    hwn, hf, hs, col = HW[key]
    xs = sorted([x for x in GAMES if x["hw"] == key], key=score_key)   # 評価とレビュー件数が多い順（2026-12-18）
    title = f"{hwn}のおすすめソフト一覧（パッケージ版・価格・発売日）｜やまのて ゲーム"
    desc = f"{hwn}のパッケージ版ソフト{len(xs)}本を、発売日・価格・楽天・Yahoo!のレビュー評価つきで紹介。楽天・Amazon・Yahoo!ショッピングのどこで買うか選べます。"
    body = (f"<h1 style='font-size:20px;margin:10px 0 6px'>{esc(hwn)}のソフト一覧</h1><p class=note>評価が高く、レビュー件数が多いソフトから順。{esc(hs)}のパッケージ版ソフト{len(xs)}本です。</p>{hw_summary(xs)}"
            f"<div class=gg>{''.join(buy_card(x, '') for x in xs)}</div>")
    page(hf, 0, title, desc, body, itemlist(xs), crumbs=((hs, gh.BASE + f"game/{hf}"),))


def top5_block():
    """人気ランキングTOP5：ファミ通（実売・重み2）・ゲオ・ヨドバシ・ビックカメラの順位を総合（複数サイトの平均。1サイトの偏りを避ける）。
    ファミ通の集計週（11/9〜15）より後に発売したソフト（GTA VI）は、ファミ通を除いて平均する。発売前の予約品は含めない。（2026-11-25 持ち主）"""
    try:
        M = json.loads((HERE / "data" / "game_rank_multi.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    by = {x["slug"]: x for x in GAMES}
    sc = []
    import sys as _s; _s.path.insert(0, str(HERE / "tools")); import work_low as _wl   # 検索の少ない作品はTOP5に載せない（2026-12-07）
    for slug, rk in M["entries"].items():
        if slug not in by or _wl.is_low(by[slug]["title"]):
            continue
        use = {k: v for k, v in rk.items() if not (k == "ファミ通" and slug in M.get("after_famitsu", []))}
        if len(use) < 2:
            continue
        w = {k: M["weights"].get(k, 1) for k in use}
        sc.append((sum(w[k] * (21 - use[k]) for k in use) / sum(w.values()), slug, use))
    sc.sort(key=lambda t: -t[0])
    cells = ""
    for i, (s_, slug, use) in enumerate(sc[:5], 1):
        x = by[slug]
        why = "・".join(f"{k}{v}位" for k, v in sorted(use.items(), key=lambda kv: kv[1]))
        cells += (f"<a class='gc rk' href='w/{slug}.html'><span class=rkn>{i}</span><div class=im>{pkg_img(x, big(x['image']), short(x['title']) + '（パッケージ）')}</div>"
                  f"<div class=n>{esc(short(x['title']))}</div><div class=m>{HW[x['hw']][2]}｜{esc(ymd(x['sales_date']))}</div>"
                  + (f"<div class=st><i>★</i>{x['rating']:.1f}<small style='font-weight:400'>（{x['reviews']:,}件）</small></div>" if x['reviews'] >= 1 else "")
                  + f"<div class=pr>¥{low_price(x):,}</div><div class=m style='font-size:11px'>{esc(why)}</div><div class=go>くわしく見る ›</div></a>")
    if not cells:
        return ""
    src = "・".join(f"<a href='{esc(s['url'])}' rel='nofollow noopener' target=_blank>{esc(s['name'])}</a>" for s in {t['name'].split(' ')[0]: t for t in M["sources"]}.values())
    return (f"<h2 class=gh2 id=ranking>🏆 人気ランキング<small style='font-weight:400;font-size:12px'>　複数サイトの売れ行きを総合</small></h2><div class=gg>{cells}</div>")


def trend_block():
    """いま検索が伸びているソフト（data/work_trend.json）。"""
    import sys as _s; _s.path.insert(0, str(HERE / "tools")); import work_trend as wt
    by = {x["slug"]: x for x in GAMES}
    cells = "".join(f"<div class=tcell>{card(by[e['id']], '')}{wt.why_html(e)}</div>" for e in wt.entries("game") if e["id"] in by)
    return f"{wt.CSS}<h2 class=gh2 id=trend>🔥 注目のソフト</h2>{wt.note()}<div class=gg>{cells}</div>" if cells else ""


def index():
    title = "PS5・Switch 2・Switchのソフトを紹介｜発売日・価格・買えるお店｜やまのて ゲーム"
    desc = f"PS5・Nintendo Switch 2・Nintendo Switchのパッケージ版ソフト{len(GAMES)}本を、発売日・価格・レビューと一緒に紹介。楽天ブックス・Amazon・Yahoo!ショッピングで買えます。"
    secs = ""
    for key in ("switch2", "ps5", "switch"):
        hwn, hf, hs, col = HW[key]
        xs = sorted([x for x in GAMES if x["hw"] == key], key=fresh_key)[:10]   # 一覧は全作品が対象（検索の少ない作品を除くのは人気ランキングだけ）
        if xs:
            secs += f"<h2 class=gh2 id={key}>{esc(hwn)}のソフト<small style='font-weight:400;font-size:12px'>　<a href='{hf}'>一覧を見る ›</a></small></h2><div class=gg>{''.join(card(x, '') for x in xs)}</div>"
    allx = "<details class=gall style='margin:22px 0 6px'><summary style='cursor:pointer;font-size:12px;color:var(--mut,#665d55)'>ソフトの一覧</summary><ul style='columns:2;column-gap:20px;padding-left:18px;font-size:13px;line-height:1.9'>" + "".join(f"<li><a href='w/{x['slug']}.html'>{esc(short(x['title']))}</a>（{HW[x['hw']][2]}）</li>" for x in sorted(GAMES, key=lambda z: z['title'])) + "</ul></details>"
    body = (f"<h1 style='font-size:20px;margin:10px 0 6px'>PS5・Switch 2・Switchのソフトを紹介</h1><div class=chips2><a href='#trend'>🔥 注目</a><a href='#ranking'>🏆 人気ランキング</a><a href='#switch2'>🎮 Switch 2</a><a href='#ps5'>🔷 PS5</a><a href='#switch'>🕹 Switch</a></div>{trend_block()}{top5_block()}{secs}{allx}")
    page("index.html", 0, title, desc, body, itemlist(sorted(GAMES, key=fresh_key)[:30]))


def build():
    for p in (OUT / "w").glob("*.html"):
        p.unlink()
    for x in GAMES:
        work(x)
    for k in HW:
        hw_page(k)
    index()
    print("ゲームページ", len(GAMES), "本")


if __name__ == "__main__":
    build()

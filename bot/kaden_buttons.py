"""家電の比較記事の各商品に「家電量販店で見る」ボタンを付ける（2026-12-01 坂田さん「家電は、家電量販店と提携できてるところは、そのボタンつけていいよ」）。
元データ：bot/data/kaden_stores.json（手元の tools/kaden_stores.py が型番で調べて作る）。ga.py の仕上げで毎回付け直す（何度実行しても同じ）。
調べた日から7日を過ぎたデータは出さない（在庫が分からないため）。お店のロゴは使わない。
   値段（税込・安い順）はAPIで調べた日と一緒に出す。調べた日から2日を過ぎたら値段だけ隠す（2026-12-01 坂田さん「家電量販店のボタンにも価格見えるようにしといて」）。Amazonの値段は規約で書けないので出さない。
Amazon（2026-12-01 坂田さん「アマゾンもあればボタンつけて」）：bot/data/kaden_amazon.json（型番→商品番号。Chromeで商品ページを開き、型番・在庫・新品を確かめたものだけ。45日で出さなくなるので毎週確かめ直す）。
その商品の欄にもうAmazonのボタンがあれば足さない。足したページは、広告の表示にAmazonを入れる。"""
import datetime
import html
import json
import re
import unicodedata
from pathlib import Path

BLOCK = re.compile(r"<!--kdn-->.*?<!--/kdn-->", re.S)
CSS = ("<style>.kdn{margin:10px 0 4px}.kdn p{margin:0 0 6px;font-size:13px;font-weight:800}.kdn p small{display:block}"
       ".kdn div{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px}"
       ".kdn a{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;min-width:0;border:2px solid #1d4ed8;border-radius:14px;padding:7px 6px;line-height:1.35;text-align:center;text-decoration:none;color:#1d4ed8;background:#fff}"
       ".kdn a span{font-size:13px;font-weight:900}.kdn a b{font-size:19px;font-weight:900;color:#111}.kdn small{font-size:11px;font-weight:700;color:#555}.kdn a span small{margin-left:4px}"
       ".kdn a.az{border-color:#b45309;color:#92400e}</style>")


def norm(s):
    return re.sub(r"[\s\-_/・]+", "", unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>]+>", " ", s)))).upper()


AZ_NOTE = "Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。"


def priced(s):
    return bool(s.get("show") and s.get("price"))


def label(s):
    """店の名前の下に出す値段（税込）と、送料が別などの一言。"""
    if not priced(s):
        return ""
    note = f"<small>{html.escape(s['postage'])}</small>" if s.get("postage") else ""
    return f"<b>¥{s['price']:,}{'〜' if s.get('from') else ''}</b>{note}"


def block(p, az=None):
    stores = sorted(p["stores"], key=lambda s: s["price"] if priced(s) else 0)   # 安い順
    links = (f"<a class=az href='{html.escape(az, quote=True)}' rel='sponsored nofollow noopener' target=_blank aria-label='{html.escape(p['model'])}をAmazonで見る'>"
             "<span>Amazon</span><small>価格はAmazonで確認</small></a>") if az else ""
    links += "".join(f"<a href='{html.escape(s['url'], quote=True)}' rel='sponsored nofollow noopener' target=_blank "
                     f"aria-label='{html.escape(p['model'])}を{html.escape(s['store'])}（{s['mall']}）で見る'><span>{html.escape(s['store'])}<small>{s['mall']}</small></span>{label(s)}</a>" for s in stores)
    head = ("Amazon・家電量販店で見る" if stores else "Amazonで見る") if az else "家電量販店で見る"
    when = ""
    if any(priced(s) for s in stores):
        d = datetime.date.fromisoformat(p["checked"])
        when = f"<small>価格は税込・{d.month}/{d.day}時点</small>"
    return f"<!--kdn-->{CSS}<div class=kdn><p>{head}（同じ型番）{when}</p><div>{links}</div></div><!--/kdn-->"


def place(t, p, az=None):
    """この型番の商品の、購入ボタンのすぐ下に入れる。場所が分からなければ何もしない。"""
    m = norm(p["model"])
    keys = [m] + ([m[:-1]] if m[-1] in "LR" else [])   # 左開き・右開きの記号は、記事の型番に無いことがある
    for bp in re.finditer(r"<!--bp:[\w-]+-->.*?<!--/bp-->", t, re.S):      # 1台ずつの紹介が並ぶ形：その商品の見出しからボタンまでに型番がある
        h3 = t.rfind("<h3", 0, bp.start())
        # 画像の説明（alt）などにも型番があるので、タグを消さずに探す
        seg = re.sub(r"[\s\-_/・]+", "", unicodedata.normalize("NFKC", BLOCK.sub("", t[h3:bp.end()]))).upper() if h3 >= 0 else ""
        if any(k in seg for k in keys):
            has = "amazon.co.jp/dp/" in BLOCK.sub("", t[h3:bp.end()])
            if has and not p["stores"]:
                return t
            return t[:bp.end()] + block(p, None if has else az) + t[bp.end():]
    heads = list(re.finditer(r"<h2 id=item\d+[^>]*>(.*?)</h2>", t, re.S))   # 順位の形
    for k, h in enumerate(heads):
        if not any(k in norm(h.group(1)) for k in keys):
            continue
        end = heads[k + 1].start() if k + 1 < len(heads) else len(t)
        i = t.find("<div class=buybox>", h.end(), end)
        j = t.find("</div>", i) if i >= 0 else -1
        if j >= 0:
            has = "amazon.co.jp/dp/" in BLOCK.sub("", t[h.end():end])
            if has and not p["stores"]:
                return t
            return t[:j + 6] + block(p, None if has else az) + t[j + 6:]
    return t


def notice(t):
    """ページの広告の表示に、足したお店の広告会社を入れる。"""
    need_vc = any("valuecommerce" in b for b in BLOCK.findall(t))
    need_az = any("class=az " in b for b in BLOCK.findall(t))

    def fix(m):
        s = m.group(0)
        if need_vc and "バリューコマース" not in s:
            s = s.replace("楽天アフィリエイト", "楽天アフィリエイト・バリューコマース", 1)
        if need_az and "Amazonアソシエイト" not in s:
            for k in ("バリューコマース（Yahoo!ショッピング）", "バリューコマース", "楽天アフィリエイト"):
                if k in s:
                    s = s.replace(k, k + "・Amazonアソシエイト", 1)
                    break
        if need_az and "適格販売" not in t:
            s += AZ_NOTE
        return s
    return re.sub(r"(?:PR｜|【PR】)この記事は[^<]{0,200}?を利用しています。(?:（[^<）]{0,40}）)?", fix, t, count=1)


# ノジマ・コジマ違いの記事（検索の着地点）：違いの表の直下に、楽天・Yahoo!の実店舗ショップで買える具体商品を3点（2026-12-22）
NKP = re.compile(r"<!--nkp-->.*?<!--/nkp-->", re.S)
NKP_PAGE = "articles/kaden-ryohanten-compare-2026.html"
NKP_ITEMS = [("electric-shaver", "ES-RT2N-K", "パナソニック メンズシェーバー ES-RT2N-K（3枚刃）"),
             ("humidifier", "FE-KX07D", "パナソニック ヒーターレス気化式加湿機 FE-KX07D"),
             ("hair-dryer", "EH-NA0K", "パナソニック ヘアードライヤー ナノケア EH-NA0K")]
NKP_CSS = ("<style>.nkp{border:2px solid #1d4ed8;border-radius:14px;padding:12px 14px;margin:14px 0;background:#fff;color:#111}.nkp h3{margin:0 0 4px;font-size:16px}"
           ".nkp .sub{margin:0 0 8px;font-size:12px;color:#555}.nkp .it{border-top:1px solid #e7e5e4;padding:8px 0}.nkp .it>b{display:block;font-size:14px;margin-bottom:6px;line-height:1.5}"
           ".nkp .bt{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px}.nkp .bt a{display:flex;flex-direction:column;align-items:center;gap:1px;border:2px solid #1d4ed8;border-radius:14px;padding:7px 6px;"
           "text-align:center;text-decoration:none;color:#1d4ed8;background:#fff;line-height:1.35}.nkp .bt a span{font-size:13px;font-weight:900}.nkp .bt a b{font-size:19px;color:#111}.nkp .bt small{font-size:11px;font-weight:700;color:#555}</style>")


def nkp_block(data, today):
    fresh = (today - datetime.timedelta(days=2)).isoformat()   # 値段は2日以内に調べたものだけ（過ぎたらブロックごと出さない）
    rows, day = [], None
    for art, model, name in NKP_ITEMS:
        p = next((x for x in data.get(art, []) if x["model"] == model), None)
        if not p or p.get("checked", "") < fresh:
            continue
        st = sorted([s for s in p.get("stores", []) if s.get("price") and s.get("url")], key=lambda s: s["price"])[:2]
        if not st:
            continue
        day = max(day or "", p["checked"])
        btn = "".join(f"<a href='{html.escape(s['url'], quote=True)}' rel='sponsored nofollow noopener' target=_blank aria-label='{html.escape(model)}を{html.escape(s['store'])}（{s['mall']}）で見る'>"
                      f"<span>{html.escape(s['store'])}<small>{s['mall']}</small></span><b>¥{s['price']:,}</b>"
                      + (f"<small>{html.escape(s['postage'])}</small>" if s.get("postage") else "") + "</a>" for s in st)
        rows.append(f"<div class=it><b>{html.escape(name)}</b><div class=bt>{btn}</div></div>")
    if len(rows) < 2 or not day:
        return ""
    d = datetime.date.fromisoformat(day)
    return (f"<!--nkp-->{NKP_CSS}<section class=nkp><h3>実際に家電量販店のネットショップで買える売れ筋</h3>"
            f"<p class=sub>【PR】楽天市場・Yahoo!ショッピングの各店（広告リンク）。同じ型番・税込・{d.month}/{d.day}時点・安い順。色は店により異なります。</p>{''.join(rows)}</section><!--/nkp-->")


def apply_nkp(root):
    page = Path(root) / NKP_PAGE
    f = Path(root) / "bot/data/kaden_stores.json"
    if not page.exists() or not f.exists():
        return 0
    t0 = page.read_text(encoding="utf-8")
    t = NKP.sub("", t0)
    b = nkp_block(json.loads(f.read_text(encoding="utf-8")), datetime.date.today())
    if b and "<!--/nk-->" in t:
        t = t.replace("<!--/nk-->", "<!--/nk-->" + b, 1)
    if t != t0:
        page.write_text(t, encoding="utf-8")
        return 1
    return 0


def apply(root="."):
    root = Path(root)
    f = root / "bot/data/kaden_stores.json"
    if not f.exists():
        return 0
    data = json.loads(f.read_text(encoding="utf-8"))
    limit = (datetime.date.today() - datetime.timedelta(days=7)).isoformat()
    af = root / "bot/data/kaden_amazon.json"
    amazon = json.loads(af.read_text(encoding="utf-8")) if af.exists() else {}
    az_limit = (datetime.date.today() - datetime.timedelta(days=45)).isoformat()
    n = apply_nkp(root)
    for art, prods in data.items():
        page = root / "articles" / f"{art}.html"
        if not page.exists():
            continue
        t0 = page.read_text(encoding="utf-8")
        t = BLOCK.sub("", t0)
        own = re.search(r"amazon\.co\.jp/[^'\"]*[?&]tag=(ymnote-[a-z]+-22)", t0)   # 記事ごとの計測の番号があれば使う（前に付けたボタンの番号も引き継ぐ）
        tag = own.group(1) if own else "shogo450e-22"
        for p in prods:
            fresh = p.get("checked", "") >= limit
            show = p.get("checked", "") >= (datetime.date.today() - datetime.timedelta(days=2)).isoformat()   # 値段は2日以内に調べたものだけ
            q = dict(p, stores=[dict(s, show=show) for s in p.get("stores", [])] if fresh else [])
            a = amazon.get(p["model"]) or {}
            az = f"https://www.amazon.co.jp/dp/{a['asin']}?tag={tag}" if a.get("checked", "") >= az_limit else None
            if q["stores"] or az:
                t = place(t, q, az)
        t = notice(t)
        if t != t0:
            page.write_text(t, encoding="utf-8")
            n += 1
    return n


if __name__ == "__main__":
    import sys
    print("家電量販店のボタン", apply(sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1])), "ページ")

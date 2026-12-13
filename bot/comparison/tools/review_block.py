"""比較記事の紹介商品に、動画ページと同じ形の「星とレビュー」を入れる（2026-11-29 持ち主「比較記事は、動画サイトみたいに星とレビュー入れて」）。
使い方：/usr/bin/python3 tools/review_block.py <記事名...>   （引数なし＝対象の全記事）
材料：data/product_reviews.json（キー「記事名__商品」→ tags と top：見出し h・要約 b・出どころ src）、
      data/product_review_stats.json（星の平均・件数・出どころ・確認日）。要約は自分の言葉。レビューの原文は載せない。
- 5商品の比較（gen_series.py などの記事）：各商品の購入ボタンの下に <!--rvw:商品-->…<!--/rvw-->、比較表の商品名の下に星。
- 以前の形の記事：「ユーザーの声」の上に大きな星を足し、コメントを同じ見た目にする。何度走らせても同じ結果。"""
import html
import json
import re
import sys
from pathlib import Path

H = Path(__file__).resolve().parent.parent
SITE = H / "site"
E = html.escape
CSS = ("<style id=prvcss>.prv{border:1px solid var(--line,#e7e5e4);border-radius:14px;padding:12px 14px;margin:14px 0;background:var(--card,#fff)}.prv>b.pvt{display:block;font-size:17px;margin-bottom:4px}"
       ".pvs{font-size:34px;line-height:1.2;margin:2px 0}.pvs .st{color:#f59e0b;letter-spacing:2px;font-size:28px}.pvs strong{margin-left:8px}.pvs .mx{font-size:16px;color:#665d55;margin-left:4px}"
       ".pvsrc{font-size:13px;color:#665d55;margin:0 0 10px;line-height:1.6}.pvtag{display:inline-block;border:1px solid var(--line,#e7e5e4);border-radius:99px;padding:3px 12px;font-size:13px;margin:0 6px 6px 0}"
       ".pvh{font-size:15px;font-weight:900;margin:10px 0 6px}.pvc{background:rgba(127,127,127,.08);border-radius:12px;padding:10px 14px;margin:0 0 8px}.pvc b{display:block;font-size:15px;line-height:1.6}.pvc p{margin:4px 0 0;font-size:15px;line-height:1.8}.pvc small{display:block;font-size:12px;color:#665d55;margin-top:4px}"
       ".pvn{font-size:11px;color:#665d55;margin:6px 0 0;line-height:1.6}.pvm{display:block;font-size:12px;font-weight:700;color:#1c1917;margin-top:3px;white-space:nowrap}.pvm i{font-style:normal;color:#f59e0b}"
       ".voice .rvs{display:block}.voice .rvc{border-left:0;background:rgba(127,127,127,.08);border-radius:12px;padding:10px 14px;margin:0 0 8px}.voice .rvc p{font-size:15px;line-height:1.8}</style>")


def stars(avg):
    n = max(0, min(5, round(float(avg))))
    return "★" * n + "☆" * (5 - n)


def head(avg, count, src, date):
    return (f"<div class=pvs><span class=st aria-hidden=true>{stars(avg)}</span><strong>{float(avg):.1f}</strong><span class=mx>/ 5</span></div>"
            f"<div class=pvsrc>{E(src)}・{int(count):,}件・{E(date)}時点</div>")


def load(name):
    p = H / "data" / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def block(rec, st):
    tags = "".join(f"<span class=pvtag>{E(t)}</span>" for t in rec.get("tags", [])[:5])
    tops = "".join(f"<div class=pvc><b>{E(x['h'])}</b><p>{E(x['b'])}</p><small>{E(x['src'])}のレビューの要約</small></div>" for x in rec.get("top", [])[:3])
    out = "<div class=prv><b class=pvt>買った人の評価と声</b>" + (head(st["avg"], st["n"], st["src"], st["date"]) if st else "")
    out += (f"<div>{tags}</div>" if tags else "") + (f"<p class=pvh>レビューの声</p>{tops}" if tops else "")
    return out + "<p class=pvn>レビューを当サイトの言葉で短くまとめました。感じ方には個人差があります。</p></div>"


def empty_block(date="2026/11/29"):
    """レビューがまだ無い商品（発売直後など）。作り話はせず、無いことを出す（2026-11-29 持ち主「全製品商品に入れる」）。"""
    return ("<div class=prv><b class=pvt>買った人の評価と声</b><div class=pvs><span class=st aria-hidden=true>☆☆☆☆☆</span><span class=mx>まだありません</span></div>"
            f"<div class=pvsrc>レビューはまだありません（{date}に楽天市場とYahoo!ショッピングで確認）。見つかりしだい載せます。</div></div>")


def apply_sections(slug, t, R, S):
    """商品ごとの見出しで区切られた記事：その商品の欄の終わり（次の見出しの前）に入れる。"""
    n = 0
    t = re.sub(r"<!--rvx:[^>]*-->.*?<!--/rvx-->", "", t, flags=re.S)
    for i, rec in R.items():
        if not (i.startswith(slug + "__") and rec.get("head")):
            continue
        for m in re.finditer(r"<h([23])[^>]*>(.*?)</h\1>", t, re.S):
            if re.sub("<[^>]+>", "", m.group(2)).strip() != rec["head"]:
                continue
            nxt = re.search(r"<h[23][^>]*>|<!--ftr-->|</main>", t[m.end():])
            at = m.end() + (nxt.start() if nxt else 0)
            if "<div class=site id=" in t[:m.start()]:   # ブランドごとの枠がある記事は、次の枠ではなく、いまの枠のいちばん下に入れる（2026-11-29）
                k = t[m.end():at].rfind("<div class=site id=")
                if k >= 0:
                    at = m.end() + k
                tail = t[:at].rstrip()
                if tail.endswith("</div>"):
                    at = len(tail) - len("</div>")
            body = block(rec, S.get(i)) if (rec.get("top") or S.get(i)) else empty_block()
            t = t[:at] + f"<!--rvx:{i}-->{body}<!--/rvx-->" + t[at:]
            n += 1
            break
    return t, n


def apply_series(slug, t, R, S):
    n = 0
    t = re.sub(r"<!--rvw:[^>]*-->.*?<!--/rvw-->", "", t, flags=re.S)
    t = re.sub(r"<!--rvm-->.*?<!--/rvm-->", "", t, flags=re.S)
    for key in re.findall(r"<!--bp:([\w-]+)-->", t):
        i = f"{slug}__{key}"
        rec, st = R.get(i), S.get(i)
        m = re.compile(rf"<!--bp:{re.escape(key)}-->.*?<!--/bp(?::{re.escape(key)})?-->", re.S).search(t)
        if not m:
            continue
        box = re.findall(r"<div class=box id=([\w-]+)>", t[:m.start()])   # 比較表のリンク先（商品欄のid）は商品の記号と違うことがある
        body = block(rec or {}, st) if (rec or st) else empty_block()
        t = t[:m.end()] + f"<!--rvw:{key}-->{body}<!--/rvw-->" + t[m.end():]
        if st and box:
            mark = f"<!--rvm--><span class=pvm><i>★</i>{float(st['avg']):.1f}（{int(st['n']):,}件）</span><!--/rvm-->"
            t = re.sub(rf"(<span class=bsn><a href='#{re.escape(box[-1])}'>.*?</a>)(</span>)", lambda x: x.group(1) + mark + x.group(2), t, 1)
        n += 1
    return t, n


def apply_voice(t):
    """以前の形の記事：商品ごとの価格欄の「レビュー◯件 ★」を、声の欄の上に大きく出す。"""
    n = 0
    t = re.sub(r"<!--vst-->.*?<!--/vst-->", "", t, flags=re.S)
    pos = 0
    while True:
        i = t.find("<div class=voice>", pos)
        if i < 0:
            break
        price = None
        for price in re.finditer(r"<span class=rv>(楽天|Yahoo!ショッピング|Yahoo!)・レビュー([\d,]+)件 ★([\d.]+)</span>", t[pos:i]):
            pass
        j = t.find("</b>", i) + 4
        d = re.search(r"（(\d{4}-\d\d-\d\d)確認）", t[i:i + 6000])
        if not price and d:   # 価格欄に件数が無いときは、声の欄の内訳から出す
            seg = t[i:i + 1500]
            dist = {int(a): int(b.replace(",", "")) for a, b in re.findall(r"<span>★([1-5])</span><i[^>]*></i><em>([\d,]+)件</em>", seg)}
            total = sum(dist.values())
            shop = re.search(r"ユーザーの声（([^）]*?)のレビュー", seg)
            if total:
                lab = (shop.group(1) if shop else "楽天").replace("楽天の", "楽天市場の").replace("のレビュー", "")
                h = f"<!--vst-->{head(sum(k * v for k, v in dist.items()) / total, total, lab + 'のレビュー', d.group(1).replace('-', '/'))}<!--/vst-->"
                t = t[:j] + h + t[j:]
                n += 1
        if price and d:
            src = {"楽天": "楽天市場のレビュー", "Yahoo!": "Yahoo!ショッピングのレビュー"}.get(price.group(1), "Yahoo!ショッピングのレビュー")
            h = f"<!--vst-->{head(price.group(3), price.group(2).replace(',', ''), src, d.group(1).replace('-', '/'))}<!--/vst-->"
            t = t[:j] + h + t[j:]
            n += 1
        pos = t.find("</div>", j) if False else j + 1
    return t, n


def apply(slug):
    p = SITE / "articles" / f"{slug}.html"
    t = old = p.read_text(encoding="utf-8")
    R, S = load("product_reviews.json"), load("product_review_stats.json")
    heads = any(k.startswith(slug + "__") and v.get("head") for k, v in R.items())
    n = 0
    if "<div class=voice>" in t:
        t, n = apply_voice(t)
    elif not heads:
        t, n = apply_series(slug, t, R, S)
    if heads:   # 見出しで区切られた記事（声の欄が無い商品もここで足す）
        t, k = apply_sections(slug, t, R, S)
        n += k
    if n:
        t = re.sub(r"<style id=prvcss>.*?</style>", "", t, flags=re.S).replace("</head>", CSS + "</head>", 1)
    if t != old:
        p.write_text(t, encoding="utf-8")
    return n


if __name__ == "__main__":
    heads = {k.split("__")[0] for k, v in load("product_reviews.json").items() if v.get("head")}
    names = sys.argv[1:] or sorted(p.stem for p in (SITE / "articles").glob("*.html")
                                   if p.stem in heads or "<div class=voice>" in p.read_text(encoding="utf-8") or "<!--bp:" in p.read_text(encoding="utf-8"))
    for s in names:
        print(s, apply(s))

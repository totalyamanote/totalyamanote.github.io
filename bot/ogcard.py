"""リンクを貼ったときの画像を、ぼやけないものに差し替える（2026-11-27 坂田さん「画像のぼやけは悪」）。

- img/og/<ページ名>.jpg（1200×630。手元の tools/og_cards.py が作る）があるページは、それを使う。
- まだ無いページで、楽天の小さい画像（200〜600ドット指定）なら、大きい指定に変える。
ga.py の apply() から呼ばれるので、手元・クラウドのどの作り直しのあとにも効く。
"""
import hashlib
import html
import importlib.util
import json
import re
from pathlib import Path

BASE = "https://totalyamanote.jp/"
OG = re.compile(r"""(<meta[^>]*property=["']?og:image["']?[^>]*?content=)(['"])([^'"]+)\2([^>]*>)""")
SIZE = re.compile(r"<!--ogsize-->.*?<!--/ogsize-->", re.S)


# ---- ページの中の写真（2026-11-27 坂田さん「サイトの中の画像のぼやけも全部直して」「比較表に画像がないのは入れて」） ----
IMG = re.compile(r"<img\b[^>]*>")
# 元の写真が小さい商品は、同じ商品の大きい公式写真に差し替える（目で見て確かめたものだけ）
BIGGER = (("kanidokoro/cabinet/428/428_r_26thum_1125_3.jpg", "kanidokoro/cabinet/428/26_428_mv.jpg"),
          ("i/n/irodorinosato_702(?![_0-9a-z-])", "i/n/irodorinosato_702_1"))


def sharp_src(tag):
    """写真の小さい指定を大きくする。楽天は600（記事の中の写真は800）、Yahoo!は大きい版。"""
    want = 800 if re.search(r"class=['\"]?(?:pki|cth|rkimg)\b", tag) is None else 400
    def up(m):
        return "_ex=%dx%d" % (want, want) if max(int(m.group(1)), int(m.group(2))) < want else m.group(0)
    if "thumbnail.image.rakuten.co.jp" in tag:
        tag = re.sub(r"_ex=(\d+)x(\d+)", up, tag)
    tag = re.sub(r"(item-shopping\.c\.yimg\.jp/i)/[cgj]/", r"\1/n/", tag)
    tag = re.sub(r"(res\.booklive\.jp/\d+/\d+/thumbnail)/(?:S|M)\.jpg", r"\1/2L.jpg", tag)
    for old, new in BIGGER:
        tag = re.sub(old, new, tag)
    return tag


def _tables():
    """比較表の見やすい形（bot/tables.py）。"""
    spec = importlib.util.spec_from_file_location("tables", Path(__file__).resolve().parent / "tables.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TABLES = _tables()


# ---- 携帯で速く・読みやすく（2026-11-29 坂田さん「携帯の速さ ひゃくてん」「重たい画像は画像変えず軽量化・読み込み時間短縮」） ----
# 写真は画面の大きさに合う版をブラウザが選ぶ。表示より小さい版は選ばれないように sizes を決める（引き伸ばさない）。
LT = re.compile(r" data-lt srcset='[^']*' sizes='[^']*'")
LTCSS = "<style id=ltcss>main>section{content-visibility:auto;contain-intrinsic-size:auto 900px}#daily,#articles,#fashion{scroll-margin-top:64px}</style>"
# 写真の軽量化以外で、色は変えない（2026-11-29 坂田さん「ページの色味変わった？」→点数のための色の変更は戻した）。
READ = "<style id=readfix>footer a,p:has(+footer) a{display:inline-block;padding:6px 0}</style>"
RAKU = re.compile(r"""src=(['"])(https://thumbnail\.image\.rakuten\.co\.jp/[^'" >?]+)\?_ex=\d+x\d+\1""")
YAHOO = re.compile(r"""src=(['"])(https://item-shopping\.c\.yimg\.jp/i)/([ln])/([^'" >?]+)\1""")
POSTER = re.compile(r"""src=(['"])((?:\.\./)*(?:/|https://totalyamanote\.jp/)?img/posters/)([\w.-]+\.webp)\1""")
HERO = re.compile(r"""src=(['"])((?:https://totalyamanote\.jp/|(?:\.\./)+)?img/articles/card-[\w-]+?)(?<!-s)(?<!-m)\.jpg(\?v=\w+)?\1""")

ARTPIC = re.compile(r"""src=(['"])((?:https://totalyamanote\.jp/|(?:\.\./)+)?img/articles/[\w-]+?)(?<!-s)(?<!-m)\.jpg(\?v=\w+)?\1""")

def _sizes(tag, before, rel):
    """この写真が画面に出る横幅（広めに見積もる）。None なら何もしない。"""
    if "gcrop" in tag or re.search(r"gcrop[^<]{0,80}>\s*$", before):   # 切り抜いて見せるパッケージ（写真は枠の123〜142%の幅。携帯で横262まで）
        return "(max-width:700px) 66vw, 380px"
    if rel == "index.html":
        return "(max-width:700px) 32vw, 280px"
    if "bsimg" in tag or re.search(r"""<a class=['"]?item[ '"][^>]*>\s*$""", before):
        return "(max-width:700px) 95vw, 360px"
    if re.search(r"class=['\"]?(?:pki|cth|rkimg)\b", tag) or re.search(r"""class=['"]?(?:price|tyrow)['"]?[^>]*>\s*$""", before):
        return "130px"
    if rel.startswith("fashion/"):   # 3列の一覧（横130〜140）
        return "(max-width:700px) 34vw, 280px"
    if rel.startswith("game/"):   # パッケージは縦長で、横は165まで
        return "(max-width:700px) 40vw, 260px"
    if rel.startswith("manga/"):   # 表紙は横170まで
        return "(max-width:700px) 42vw, 260px"
    return "(max-width:700px) 50vw, 300px"


# 楽天の ?_ex=N×N は「N四方に収める」指定。縦長の写真は横が N より小さいので、実際の横幅で伝える（ぼやけないように・2026-11-29）
# 値は店ごとの横÷縦の小さいほう（11/29に376枚を実測）。載っていない店は 0.82。
TALL = {"book": 0.61, "jism": 0.62, "rakutenkobo-ebooks": 0.65, "biccamera": 0.55, "anuans": 0.75, "bluelotus": 0.75, "onitsukatiger": 0.75, "gamedarake": 1.0}


def _ratio(url):
    m = re.search(r"/@0_mall/([\w-]+)/", url) or re.search(r"rakuten\.co\.jp/([\w-]+)/", url)
    return TALL.get(m.group(1), 0.82) if m else 0.82


def _srcset(tag, before, rel, root):
    """(src の終わりの位置, srcset, sizes)。当てはまらなければ None。"""
    h = HERO.search(tag)
    if h and "mhero" in tag:
        u, v = h.group(2), h.group(3) or ""
        name = u.rsplit("/", 1)[1]
        if (Path(root) / "img/articles" / f"{name}-m.jpg").exists():
            return h.end(), f"{u}-s.jpg 640w, {u}-m.jpg 800w, {u}.jpg{v} 1200w", "(max-width:760px) 93vw, 760px"
        return None
    if h and rel in ("index.html", "compare/index.html"):   # トップと比較一覧の記事の小さい写真（携帯で横166）は軽い版を選べるようにする（2026-12-01）
        u, v = h.group(2), h.group(3) or ""
        if (Path(root) / "img/articles" / f"{u.rsplit('/', 1)[1]}-s.jpg").exists():
            return h.end(), f"{u}-s.jpg 640w, {u}.jpg{v} 1200w", "(max-width:700px) 46vw, 380px"
    a = ARTPIC.search(tag)
    if a and rel == "compare/index.html":   # 比較一覧の card- 以外の写真も、軽い版があれば使う（2026-12-25）
        u = a.group(2)
        if (Path(root) / "img/articles" / f"{u.rsplit('/', 1)[1]}-s.jpg").exists():
            return a.end(), f"{u}-s.jpg 640w, {u}.jpg{a.group(3) or ''} 1200w", "(max-width:700px) 46vw, 380px"
    q = POSTER.search(tag)
    if q:
        f = Path(root) / "img/posters/s/sizes.json"
        w = json.loads(f.read_text(encoding="utf-8")).get(q.group(3)) if f.exists() else None
        if not w:
            return None
        mf = Path(root) / "img/posters/m/sizes.json"
        mw = json.loads(mf.read_text(encoding="utf-8")).get(q.group(3)) if mf.exists() else None
        ss = [f"{q.group(2)}s/{q.group(3)} 400w"]
        if mw and mw > 400:
            ss.append(f"{q.group(2)}m/{q.group(3)} {mw}w")   # 高精細の携帯はこれを選ぶ（大きい元の画像を読ませない・2026-12-01）
        if not mw or w > mw:
            ss.append(f"{q.group(2)}{q.group(3)} {w}w")
        return q.end(), ", ".join(ss), "(max-width:700px) 46vw, 240px"
    sizes = _sizes(tag, before, rel)
    if not sizes:
        return None
    r = RAKU.search(tag)
    if r:
        u = r.group(2)
        k = _ratio(u)
        return r.end(), ", ".join(f"{u}?_ex={n}x{n} {int(n * k)}w" for n in (300, 500, 800)), sizes
    y = YAHOO.search(tag)
    if y:
        steps = (("j", 300), ("l", 600), ("n", 900)) if y.group(3) == "n" else (("j", 300), ("l", 600))
        return y.end(), ", ".join(f"{y.group(2)}/{k}/{y.group(4)} {w}w" for k, w in steps), sizes
    return None


def _first_photos(t, rows):
    """画面の上に出る最初の写真は、後回しにしないで先に読み込む。"""
    start = max(t.find("</header>"), t.find("<main"), 0)
    n = 0
    out, last = [], 0
    for m in IMG.finditer(t, start):
        tag = m.group(0)
        w = re.search(r"width=['\"]?(\d+)", tag)
        if re.search(r"brand/logo|img/stores/|img/logos/", tag) or (w and int(w.group(1)) < 60):
            continue
        new = re.sub(r""" loading=(['"]?)lazy\1""", "", tag)
        if "fetchpriority" not in new:
            new = new[:-1].rstrip("/") + " fetchpriority=high>"
        out.append(t[last:m.start()] + new); last = m.end()
        n += 1
        if n == rows:
            break
    return "".join(out) + t[last:]


# 一覧ページの2段目より下は、画面に近づくまで描かない・写真も読まない
LISTCSS = ("<style id=listcss>main>div.pg~div.pg,main>div.zg~div.zg,main>div.gg~div.gg,main>div.ngrid~div.ngrid,main>div.ngrid~div.grid"
           "{content-visibility:auto;contain-intrinsic-size:auto 800px}</style>")
PC = re.compile(r"<link rel=preconnect data-pc href='[^']*'>|<link rel=preload data-pc as=image [^>]*>")


def _hero_only(t):
    """比較記事：上の大きい画像だけを先に取りに行き、ほかの写真はあとで読む。返り値は (ページ, 先読みの指定)。"""
    hero = next((m.group(0) for m in IMG.finditer(t) if "mhero" in m.group(0) and "srcset=" in m.group(0)), None)
    if not hero:
        return None, ""

    def fix(m):
        tag = m.group(0)
        if "mhero" in tag:
            tag = re.sub(r""" loading=(['"]?)lazy\1""", "", tag)
            return tag if "fetchpriority" in tag else tag[:-1].rstrip("/") + " fetchpriority=high>"
        if "brand/logo" in tag:
            return tag
        tag = tag.replace(" fetchpriority=high", "")
        return tag if "loading=" in tag else tag[:-1].rstrip("/") + " loading=lazy>"
    ss = re.search(r"srcset='([^']*)' sizes='([^']*)'", hero)
    pre = f"<link rel=preload data-pc as=image imagesrcset='{ss.group(1)}' imagesizes='{ss.group(2)}' fetchpriority=high>" if ss else ""
    return IMG.sub(fix, t), pre


def light(t, rel, root):
    def one(m):
        tag = m.group(0)
        if "srcset=" in tag:
            return tag
        got = _srcset(tag, t[max(0, m.start() - 200):m.start()], rel, root)
        if not got:
            return tag
        end, ss, sizes = got
        return tag[:end] + f" data-lt srcset='{ss}' sizes='{sizes}'" + tag[end:]
    t = IMG.sub(one, t)
    t = PC.sub("", re.sub(r"<style id=(?:ltcss|readfix|listcss)>.*?</style>", "", t))   # 中身を直したときに入れ替える
    css = READ
    if rel == "index.html":
        # 特集の小さい写真（背景。表示は横100〜134）
        t = re.sub(r"(background-image:url\('https://thumbnail\.image\.rakuten\.co\.jp/[^'?]+\?_ex=)\d+x\d+", r"\g<1>400x400", t)
        t = re.sub(r"(background-image:url\('https://item-shopping\.c\.yimg\.jp/i)/n/", r"\1/l/", t)
        css = LTCSS + READ
    else:
        pre = ""
        art = _hero_only(t) if rel.startswith("articles/") else (None, "")
        if art[0] is not None:
            t, pre = art
        else:
            t = _first_photos(t, 3 if rel.startswith("fashion/") else 2)   # 最初の1段分
        if not rel.startswith("articles/"):
            css = LISTCSS + READ
        hosts = []   # 最初の写真がほかのサーバーにあるときは、先につないでおく
        for tag in re.findall(r"<img\b[^>]*fetchpriority=high[^>]*>", t):
            m = re.search(r"""src=['"](https://(?:item-shopping\.c\.yimg\.jp|thumbnail\.image\.rakuten\.co\.jp))/""", tag)
            if m and m.group(1) not in hosts:
                hosts.append(m.group(1))
        css = pre + "".join(f"<link rel=preconnect data-pc href='{h}'>" for h in hosts) + css
    return t.replace("</head>", css + "</head>", 1)


def photos(t):
    t = IMG.sub(lambda m: sharp_src(m.group(0)), t)
    return IMG.sub(lambda m: sharp_src(m.group(0)), TABLES.apply(t))


# ダークモードは使わない（2026-11-29 坂田さん「ダークモード不要」）。携帯が暗い画面の設定でも、同じ明るい画面で出す。
DARK = re.compile(r"@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)\s*\{")
LIGHTMETA = '<meta name=color-scheme content="only light">'


def nodark(t):
    """暗い画面向けの指定を外し、ブラウザにも自動で暗くしないよう伝える。何度実行しても同じ。"""
    while True:
        m = DARK.search(t)
        if not m:
            break
        depth, i = 1, m.end()
        while i < len(t) and depth:
            depth += {"{": 1, "}": -1}.get(t[i], 0)
            i += 1
        if depth:   # 閉じかっこが合わないときは触らない
            break
        t = t[:m.start()] + t[i:]
    if LIGHTMETA not in t:
        head = re.search(r"<head(?:\s[^>]*)?>", t)
        at = head.end() if head else t.index("</head>")
        t = t[:at] + LIGHTMETA + t[at:]
    return t


# 検索結果やおすすめ欄で、写真を大きく出してよいとGoogleに伝える（2026-11-29 坂田さん「SEO対策ばっちりしといて」）。
BIGIMG = '<meta name=robots content="max-image-preview:large">'


def big_preview(t):
    """検索に出さない指定などがすでにあるページはそのまま。何度実行しても同じ。"""
    if re.search(r"""<meta[^>]*name=["']?robots\b""", t) or LIGHTMETA not in t:
        return t
    return t.replace(LIGHTMETA, LIGHTMETA + BIGIMG, 1)


# 比較記事の「よくある質問」に、検索されている聞き方の質問を足す（2026-11-29 坂田さん「SEO対応 がつんと」）。
# bot/data/faq_extra.json：ページ → [[質問, 答え]]。答えは記事に書いてある事実だけ。何度実行しても同じ。
FAQX = re.compile(r"<!--faqx-->.*?<!--/faqx-->", re.S)
FAQHEAD = re.compile(r"<h2[^>]*>よくある質問</h2>")
LDJSON = re.compile(r"""(<script type=["']?application/ld\+json["']?>)(.*?)(</script>)""", re.S)


def faq_extra(t, rel):
    p = Path(__file__).resolve().parent / "data" / "faq_extra.json"
    try:
        qa = json.loads(p.read_text(encoding="utf-8")).get(rel)
    except (FileNotFoundError, json.JSONDecodeError):
        qa = None
    if not qa:
        return t
    t = FAQX.sub("", t)
    m = FAQHEAD.search(t)
    if not m:
        return t
    box = re.match(r"\s*(?:<!--[^>]*-->\s*)*<div class=box>", t[m.end():])   # そのページの質問の形に合わせる
    if box:
        rows = "".join(f"<div class=box><p><b>Q. {html.escape(q)}</b></p><p>A. {html.escape(a)}</p></div>" for q, a in qa)
    else:
        rows = "".join(f"<h3>{html.escape(q)}</h3><p>{html.escape(a)}</p>" for q, a in qa)
    t = t[:m.end()] + "<!--faqx-->" + rows + "<!--/faqx-->" + t[m.end():]

    def ld(m2):
        if "FAQPage" not in m2.group(2):
            return m2.group(0)
        data = json.loads(m2.group(2))
        todo = [data]
        while todo:
            x = todo.pop()
            if isinstance(x, list):
                todo += x
            elif isinstance(x, dict):
                if x.get("@type") == "FAQPage":
                    names = {q for q, _ in qa}
                    x["mainEntity"] = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa] + [
                        e for e in x.get("mainEntity", []) if e.get("name") not in names]
                todo += list(x.values())
        return m2.group(1) + json.dumps(data, ensure_ascii=False) + m2.group(3)
    return LDJSON.sub(ld, t)


def swap(root, path, t):
    rel = Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    t = big_preview(nodark(light(photos(LT.sub("", faq_extra(t, rel))), rel, root)))
    card = Path(root) / "img" / "og" / (rel[:-5].replace("/", "__") + ".jpg")
    t = SIZE.sub("", t)
    m = OG.search(t)
    if card.exists():
        url = BASE + "img/og/" + card.name + "?v=" + hashlib.md5(card.read_bytes()).hexdigest()[:8]
        size = "<!--ogsize--><meta property=og:image:width content=1200><meta property=og:image:height content=630><!--/ogsize-->"
        if m:
            old = m.group(3)
            t = t[:m.start()] + m.group(1) + "'" + url + "'" + m.group(4) + size + t[m.end():]
            if "/img/og/" not in old and "/img/brand/" not in old:   # Google向けの画像指定も同じものに
                t = t.replace('"image": ["' + old + '"]', '"image": ["' + url + '"]')
            return t
        return t.replace("</head>", "<!--ogsize--><meta property=og:image content='" + url + "'><!--/ogsize--></head>", 1)
    if m and "thumbnail.image.rakuten.co.jp" in m.group(3):
        url = re.sub(r"_ex=\d+x\d+", "_ex=800x800", m.group(3))
        return t[:m.start(3)] + url + t[m.end(3):]
    return t

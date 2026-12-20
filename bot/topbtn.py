"""全ページの「最初の画面付近に買うボタン」を入れる（何度回しても同じ）。2026-12-18
理由：ボタンが下にあるページ・無いページは押されない（data/analysis_20261218.md）。「ボタンがないと意味ない。基本中の基本」。
やること：本文の最初（<!--/upd--> の直後。無ければ最初の </h1> の直後）に <!--topbtn:v1-->…<!--/topbtn--> を1つ入れる。
 1) bot/data/topbtn.json に書いたページは、その内容（ボタンは既存の広告リンクの複製・楽天の検索リンク）で入れ替える。
 2) 書いていなくても、ボタンが0個、または最初のボタンが本文の25%より下のページは、ページ内の最初の広告リンクから自動で作って入れる（新規ページも自動で付く）。
 3) 戻し・消えたとき：更新の最後（visual_apply.py）で毎回走るので、ほかの更新で消えても戻る。
 4) EXEMPT は、買うものが無い／移動ページ。理由つき。
使い方: python bot/topbtn.py [--dry] [--list]
"""
import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

BASE = Path(__file__).resolve().parent
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
SPEC = BASE / "data" / "topbtn.json"
esc = html.escape

# 買うボタンとして数える広告リンク
AD_RE = re.compile(r"<a\b[^>]*\bhref=['\"]?(https?://(?:hb\.afl\.rakuten\.co\.jp|ck\.jp\.ap\.valuecommerce\.com|"
                   r"h\.accesstrade\.net|px\.a8\.net|amzn\.to|www\.amazon\.co\.jp)[^'\" >]*)[^>]*>", re.I)
TAG = re.compile(r"<[^>]+>")
THRESH = 25.0          # これより下に最初のボタンがあるページに上部ボタンを入れる（%）
RAK = "https://hb.afl.rakuten.co.jp/hgc/57dc701b.77fbee9f.57dc701c.c4aa7bb8/?pc="

# 点検の対象外（理由つき）
SKIP_DIRS = ("bot/", ".git/", "instagram/", "img/", "drafts/")
SKIP_FILES = {"404.html", "about.html", "privacy.html", "compare-method.html", "recent.html", "sale.html"}
EXEMPT = {
    "articles/ai-agent-compare-2026.html": "ChatGPT・Claude等は提携の広告リンクが無く、既存の買うボタンを置けない（要・提携）",
}


def is_stub(h):
    """移動ページ（自動で別ページへ飛ぶだけ）"""
    return bool(re.search(r"http-equiv=['\"]?refresh", h, re.I)) or ("<title>移動しました" in h)


def body(h):
    t = re.sub(r"(?is)<head.*?</head>|<style.*?</style>|<script.*?</script>|<!--hdr-->.*?<!--/hdr-->|<!--.*?-->", "", h)
    return re.sub(r"(?is)<noscript.*?</noscript>", "", t)


def analyze(h):
    """(ボタン数, 最初のボタンの本文内位置%（なければNone）)"""
    t = body(h)
    n, first, pos, total = 0, None, 0, 0
    for m in AD_RE.finditer(t):
        total += len(re.sub(r"\s+", "", TAG.sub("", t[pos:m.start()])))
        if first is None:
            first = total
        n += 1
        pos = m.end()
    total += len(re.sub(r"\s+", "", TAG.sub("", t[pos:])))
    return n, (None if first is None else 100.0 * first / max(total, 1))


def mall(href):
    if "hb.afl.rakuten" in href:
        return "楽天", "#bf0000"
    if "amazon.co.jp" in href or "amzn.to" in href:
        return "Amazon", "#232f3e"
    if "accesstrade" in href:
        return "U-NEXT", "#7c3aed"
    if "pid=892746726" in href:
        return "ブックライブ", "#be123c"
    if "valuecommerce" in href:
        return "Yahoo!ショッピング", "#e8590c"
    return "公式", "#0f766e"


def derive(h):
    """ページ内の最初の広告リンクから、上部ボタンの内容を作る（自動）。無ければ None。"""
    t = body(h)
    m = AD_RE.search(t)
    if not m:
        return None
    end = t.find("</a>", m.end())
    inner = t[m.end():end]
    txt = re.sub(r"\s+", " ", html.unescape(TAG.sub("", inner))).strip()
    href = html.unescape(m.group(1))
    # 同じタグの href 全体（& を含む）を取り直す
    full = re.search(r"href=['\"]?([^'\" >]+)", m.group(0)).group(1)
    href = html.unescape(full)
    name, color = mall(href)
    if "store.shopping.yahoo.co.jp%2Fzozo%2F" in href:
        name = "ZOZOTOWN"
    hs = re.findall(r"<h[23][^>]*>(.*?)</h[23]>", t[:m.start()], re.S)
    hd = re.sub(r"\s+", " ", html.unescape(TAG.sub("", hs[-1]))).strip() if hs else ""
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S)
    h1 = re.sub(r"\s+", " ", html.unescape(TAG.sub("", h1.group(1)))).strip() if h1 else ""
    mm = re.match(r"(.+?)の(人気商品|商品|返礼品|おすすめ)", hd)
    head = (mm.group(1) + "の" + ("返礼品" if mm.group(2) == "返礼品" else "人気商品")) if mm else (hd if 0 < len(hd) <= 22 else h1[:22])
    price = re.search(r"¥([\d,]+)", txt)
    rev = re.search(r"レビュー([\d,]+)件", txt)
    small = f"¥{price.group(1)}" if price else ""
    if rev:
        head += f"（レビュー{rev.group(1)}件）"
    if re.search(r"見る|探す", txt) and not price and len(txt) <= 40:
        label = re.sub(r"[（(]PR[）)]", "", txt).strip()
    else:
        label = f"{name}で見る ›"
    if not label.endswith("›"):
        label += " ›"
    am = re.search(r"aria-label=['\"]([^'\"]+?)を(?:楽天|Yahoo!|Amazon)(?:市場)?で(?:買う|見る)", m.group(0))
    return {"head": head, "btns": [{"label": label, "small": small, "href": href, "c": color}], "name": am.group(1) if am else ""}


def derive_many(h, n=2):
    """最初の商品の、同じ商品への広告リンクを最大n個（楽天・Yahoo!）。ゲームの一覧などで使う。"""
    t = body(h)
    out, name0 = [], None
    for m in AD_RE.finditer(t):
        am = re.search(r"aria-label=['\"]([^'\"]+?)を(楽天|Yahoo!|Amazon)(?:市場)?で(?:買う|見る)", m.group(0))
        if not am or "amazon" in m.group(1):
            continue
        if name0 is None:
            name0 = am.group(1)
        if am.group(1) != name0:
            break
        href = html.unescape(re.search(r"href=['\"]?([^'\" >]+)", m.group(0)).group(1))
        out.append({"label": f"{am.group(2)}で見る ›", "small": "", "href": href, "c": mall(href)[1]})
        if len(out) >= n:
            break
    return name0, out


def resolve(spec):
    """JSON の指定を、ボタンの中身にする。via_page＝ほかのページの最初の商品のリンクを借りる（毎日の更新に追いつく）。"""
    if "via_page" in spec:
        h = (SITE / spec["via_page"]).read_text(encoding="utf-8", errors="ignore")
        name, btns = derive_many(h, spec.get("n", 2))
        if not btns:
            d = derive(h)
            if not d:
                return None
            btns, name = d["btns"][:1], d.get("name", "")
        return {"head": spec.get("head", "{name}").replace("{name}", name or ""), "sub": spec.get("sub", ""), "btns": btns}
    if "via_first_work_of" in spec:
        hub = (SITE / spec["via_first_work_of"]).read_text(encoding="utf-8", errors="ignore")
        hub = re.sub(r"(?is)<!--hdr-->.*?<!--/hdr-->", "", hub)
        m = re.search(r"<a href=['\"](?:\.\./)?(w/[^'\"#]+\.html)[^>]*>(『[^<]+』)</a>", hub)
        if not m:
            return None
        wp = SITE / Path(spec["via_first_work_of"]).parts[0] / m.group(1)
        wh = body(wp.read_text(encoding="utf-8", errors="ignore"))
        pick = None
        for a in AD_RE.finditer(wh):
            end = wh.find("</a>", a.end())
            txt = re.sub(r"\s+", " ", html.unescape(TAG.sub("", wh[a.end():end]))).strip()
            if "pid=892726197" in a.group(1) and "ebookjapan" in a.group(1) or txt.startswith("ebookjapan"):
                pick = (a.group(1), txt)
                break
        if not pick:
            a = AD_RE.search(wh)
            if not a:
                return None
            pick = (a.group(1), "")
        href = html.unescape(pick[0])
        vol = re.search(r"(\d+巻)", pick[1])
        lab = "ebookjapanで" + (vol.group(1) + "を" if vol else "") + "見る ›" if "ebookjapan" in pick[1] else "続きを見る ›"
        return {"head": spec.get("head", "{title}").replace("{title}", m.group(2)), "sub": spec.get("sub", ""),
                "btns": [{"label": lab, "small": "", "href": href, "c": mall(href)[1]}]}
    return spec


def render(spec):
    btns = ""
    one = len(spec["btns"]) == 1
    for b in spec["btns"]:
        small = f"<small style='display:block;font-size:11px;font-weight:700;color:#fff'>{esc(b['small'])}</small>" if b.get("small") else ""
        aria = esc(b.get("aria") or (spec.get("head", "") + " " + b["label"]).strip())
        btns += (f"<a href='{esc(b['href'])}' rel='sponsored nofollow noopener' target=_blank aria-label='{aria}' "
                 f"style='flex:1 1 {'100%' if one else '140px'};min-width:0;box-sizing:border-box;text-align:center;background:{b.get('c', '#bf0000')};color:#fff!important;font-weight:900;font-size:16px;"
                 f"line-height:1.35;border-radius:12px;padding:12px 8px;text-decoration:none;box-shadow:0 4px 0 rgba(0,0,0,.2)'>"
                 f"{esc(b['label'])}{small}</a>")
    btns = f"<div style='display:flex;gap:8px;flex-wrap:wrap;margin-top:6px'>{btns}</div>"
    head = (f"<p style='margin:0;font-weight:900;font-size:15px;line-height:1.5;color:#111'>{esc(spec['head'])}</p>" if spec.get("head") else "")
    sub = (f"<p style='margin:2px 0 0;font-size:12px;color:#665d55'>{esc(spec['sub'])}</p>" if spec.get("sub") else "")
    if any("amazon.co.jp" in b["href"] or "amzn.to" in b["href"] for b in spec["btns"]):
        btns += "<p style='margin:6px 0 0;font-size:11px;color:#665d55'>Amazonのアソシエイトとして、当サイトは適格販売により収入を得ています。</p>"
    return ("<!--topbtn:v1--><div class=topbtn style='border:2px solid #bf0000;border-radius:14px;background:var(--card,#fff);"
            f"padding:10px 12px;margin:10px 0;overflow-wrap:anywhere'>{head}{sub}{btns}</div><!--/topbtn-->")


AMZ_DEFAULT_TAG = "shogo450e-22"   # サイト共通のタグ（ページ別・manga/ の表は amazon_tags.py が毎朝あとから置き換える）


def amz_button(rel, h, spec, kw):
    """Amazonの検索リンクのボタン（商品ページは開かない・星やレビュー数は載せない）。2026-12-18 持ち主「Amazonタグがないページにもつけなさい」
    ZOZO専用のページ（上のボタンがZOZOTOWN）には置かない。すでにAmazonのボタンがあれば足さない。"""
    if any("amazon" in b["href"] or "amzn.to" in b["href"] for b in spec["btns"]):
        return None
    if any("zozo" in b["href"].lower() or "ZOZO" in b["label"] or "ZOZO" in spec.get("head", "") for b in spec["btns"]):
        return None
    if not kw:
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
        kw = re.sub(r"[【】\[\]｜|（）()]|20\d\d年?|比較|徹底|おすすめ|最新|ランキング", " ", html.unescape(TAG.sub("", h1.group(1)))) if h1 else ""
        kw = re.sub(r"\s+", " ", kw).strip()[:24]
    if not kw:
        return None
    m = re.search(r"amazon\.co\.jp[^'\" >]*?tag=([A-Za-z0-9\-]+-22)", h)
    tag = m.group(1) if m else ("ymnote-manga-22" if rel.startswith("manga/") else AMZ_DEFAULT_TAG)
    return {"label": "Amazonで探す ›", "small": "", "href": f"https://www.amazon.co.jp/s?k={quote(kw)}&tag={tag}", "c": "#232f3e"}


def put(h, block):
    if "<!--topbtn:" in h:
        return re.sub(r"<!--topbtn:[^>]*-->.*?<!--/topbtn-->", lambda _: block, h, count=1, flags=re.S)
    if "<!--/upd-->" in h:
        return h.replace("<!--/upd-->", "<!--/upd-->" + block, 1)
    i = h.find("</h1>")
    if i < 0:
        return h
    return h[:i + 5] + block + h[i + 5:]


NO_TOPBTN = {"compare/index.html", "video/anime.html", "video/drama.html", "video/faq.html", "video/index.html", "video/movie.html", "video/theme/manga-origin.html", "video/theme/mihoudai.html", "manga/faq.html", "manga/index.html", "manga/theme/free-now.html", "game/index.html"}   # 一覧・Q&Aページは上の大きなボタンを置かない（2026-12-20 持ち主OK）


def pages():
    for p in sorted(SITE.rglob("*.html")):
        rel = p.relative_to(SITE).as_posix()
        if rel.startswith(SKIP_DIRS) or rel in SKIP_FILES or rel.startswith("google") or "/google" in rel:
            continue
        if rel in NO_TOPBTN or (rel.startswith("fashion/") and rel != "fashion/index.html"):   # ファッションのジャンルページは上の大きなボタンを置かない（2026-12-20 持ち主「このボタンよくわからない・いらない」）
            continue
        yield rel, p


DISABLED = True   # 2026-12-20 持ち主「そのボタンは全ページいらない」。戻すときは False（外した分は topbtn.json から再生成）


def main():
    if DISABLED:
        print("topbtn 停止中（持ち主の指示 2026-12-20）")
        return
    dry = "--dry" in sys.argv
    specs = json.loads(SPEC.read_text(encoding="utf-8")) if SPEC.exists() else {}
    changed = auto = skipped = 0
    for rel, p in pages():
        h = p.read_text(encoding="utf-8", errors="ignore")
        if is_stub(h) or rel in EXEMPT or "<h1" not in h:
            continue
        spec = specs.get(rel)
        if spec is None:
            has = "<!--topbtn:" in h
            if has:      # 自動で入れたもの：外したページ（元から上にボタンがある）は触らない。まだ要るなら残す
                continue
            n, pct = analyze(h)
            if n and pct <= THRESH:
                continue
            spec = derive(h)
            if not spec:
                print("要対応（ボタン0・自動で作れない）:", rel)
                skipped += 1
                continue
            auto += 1
        spec = resolve(spec)
        if not spec:
            print("要対応（上部ボタンの中身が作れない）:", rel)
            skipped += 1
            continue
        amz = amz_button(rel, h, spec, (specs.get(rel) or {}).get("amz"))
        if amz:
            spec = dict(spec, btns=list(spec["btns"]) + [amz])
        h2 = put(h, render(spec))
        if h2 != h:
            changed += 1
            if not dry:
                p.write_text(h2, encoding="utf-8")
            if "--list" in sys.argv:
                print("topbtn:", rel)
    print(f"topbtn 更新{changed}件（うち自動{auto}）／作れず{skipped}")


if __name__ == "__main__":
    main()

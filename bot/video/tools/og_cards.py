"""SNSにリンクを貼ったときに出る画像（1200×630）を、ぼやけない大きさで作る（2026-11-27 持ち主「画像のぼやけは悪」）。

使い方：python3 tools/og_cards.py [--force] [--only articles/osechi.html ...]
- 画像は site/img/og/<ページ名>.jpg。ページ側への差し込みは site/bot/ogcard.py（ga.py から毎回呼ばれる）。
- 写真は、いちばん大きい元の画像を使い、引き伸ばさない（大きく見せるために拡大すると必ずぼやける）。
- 値段や無料の期限は画像に入れない（あとで古くなるため）。
"""
import glob
import hashlib
import html
import importlib.util
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent.parent
SITE = HERE / "site"
OUT = SITE / "img" / "og"
SRC = HERE / "data" / "og_sources.json"   # ページごとに使った元画像（変わったら作り直す）
W, H = 1200, 630
DARK, WHITE, GOLD, RED = (26, 22, 20), (255, 255, 255), (255, 208, 90), (191, 0, 0)
CREAM, BRAND = (250, 245, 236), (196, 62, 38)
VER = "4"   # 見た目を変えたら上げる


def F(size, w=8):
    for p in ("/System/Library/Fonts/ヒラギノ角ゴシック W%d.ttc" % w,
              "/usr/share/fonts/opentype/noto/NotoSansCJK-%s.ttc" % ("Black" if w >= 8 else "Bold" if w >= 6 else "Regular")):
        if __import__("os").path.exists(p):
            return ImageFont.truetype(p, size)
    raise SystemExit("日本語フォントがありません（fonts-noto-cjk と fonts-noto-cjk-extra を入れてください）")


def load(u):
    if u.startswith("https://totalyamanote.jp/"):
        u = str(SITE / u.split(".jp/", 1)[1].split("?")[0])
    if u.startswith("http"):
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read()))
    else:
        im = Image.open(u)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, WHITE + (255,))
        bg.alpha_composite(im)
        im = bg
    return im.convert("RGB")


def contain(im, w, h):
    """はみ出さず、拡大もしない。"""
    s = min(w / im.width, h / im.height, 1.0)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def wrap(d, text, font, width):
    """英単語は途中で切らず、日本語は区切り記号のあとを優先して折り返す。"""
    parts = [p for p in re.split(r"(?<=[ 　・｜、。！？!?」』）)〜])|(?=[「『（(｜〜])", text) if p]
    lines, cur = [], ""
    for p in parts:
        if d.textlength(cur + p, font=font) <= width:
            cur += p
            continue
        if cur:
            lines.append(cur.strip())
            cur = ""
        for tok in re.findall(r"[A-Za-z0-9×'’.:&!?+\-]+|.", p):
            if d.textlength(cur + tok, font=font) > width and cur:
                lines.append(cur.strip())
                cur = ""
            cur += tok
    if cur.strip():
        lines.append(cur.strip())
    return lines


def fit(d, text, width, size, maxlines, w, low):
    while True:
        f = F(size, w)
        ls = wrap(d, text, f, width)
        lonely = len(ls) > 1 and len(ls[-1]) <= 2   # 最後の行が1〜2文字だけにならないようにする
        if size <= low or (len(ls) <= maxlines and not lonely and all(d.textlength(l, font=f) <= width for l in ls)):
            break
        size -= 2
    if len(ls) > maxlines:
        ls = ls[:maxlines]
        ls[-1] = ls[-1][:-1] + "…"
    return ls, f, size


def block(d, text, x, y, width, size, maxlines, fill, w=8, low=30, gap=1.28):
    ls, f, size = fit(d, text, width, size, maxlines, w, low)
    for l in ls:
        d.text((x, y), l, font=f, fill=fill)
        y += round(size * gap)
    return y


def photos_card(title, sub, pics):
    """比較記事：上に大きな題名、下に商品写真3枚。左下はXがページ名を重ねるので空ける。"""
    c = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(c)
    size = 76
    while d.textlength(title, font=F(size, 9)) > W - 80 and size > 44:
        size -= 2
    d.text((W / 2, 70), title, font=F(size, 9), fill=WHITE, anchor="mm")
    d.text((W / 2, 140), sub, font=F(32, 7), fill=GOLD, anchor="mm")
    n = len(pics)
    gap = 24
    tw = min(368, (W - gap * (n + 1)) // n)
    x = (W - (tw * n + gap * (n - 1))) // 2
    y = 182
    for p in pics:
        d.rounded_rectangle([x, y, x + tw, y + 368], 18, fill=WHITE)
        q = contain(p, tw - 12, 356)
        c.paste(q, (x + (tw - q.width) // 2, y + (368 - q.height) // 2))
        x += tw + gap
    return c


def cover_card(title, sub, label, pic):
    """作品ページ：左に表紙（拡大しない）、右に作品名。背景は表紙をぼかしたもの。"""
    bg = pic.resize((W, round(pic.height * W / pic.width)), Image.LANCZOS)
    bg = bg.crop((0, max(0, (bg.height - H) // 2), W, max(0, (bg.height - H) // 2) + H)).filter(ImageFilter.GaussianBlur(40))
    c = Image.blend(bg, Image.new("RGB", (W, H), DARK), 0.78)
    d = ImageDraw.Draw(c)
    q = contain(pic, 430, 506)   # Xは画像の下（約80ドット）にページ名を重ねるので、そこは空ける
    px, py = 60 + (430 - q.width) // 2, 26 + (506 - q.height) // 2
    d.rectangle([px - 6, py - 6, px + q.width + 5, py + q.height + 5], fill=WHITE)
    c.paste(q, (px, py))
    x, width = 545, W - 545 - 50
    f = F(30, 8)
    lw = d.textlength(label, font=f)
    d.rounded_rectangle([x, 92, x + lw + 44, 148], 28, fill=RED)
    d.text((x + 22, 120), label, font=f, fill=WHITE, anchor="lm")
    y = block(d, title, x, 186, width, 68, 3, WHITE, w=9, low=40)
    if sub:
        block(d, sub, x, y + 18, width, 32, 3, GOLD, w=6, low=26)
    return c


def brand_card(title, sub):
    """一覧ページなど：サイト名と、ページ名だけの読みやすい画像。"""
    c = Image.new("RGB", (W, H), BRAND)
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([34, 34, W - 34, H - 96], 30, fill=CREAM)
    d.text((88, 80), "やまのて", font=F(44, 9), fill=BRAND)
    size = 80
    while True:   # 題名と一言が白い枠に収まる大きさにする
        ls, f, got = fit(d, title, W - 176, size, 3, 9, 40)
        if 170 + len(ls) * round(got * 1.28) <= 430 or got <= 40:
            break
        size = got - 4
    y = block(d, title, 88, 170, W - 176, got, 3, DARK, w=9, low=40)
    if sub:
        block(d, sub, 88, y + 14, W - 176, 32, 1, (102, 93, 85), w=6, low=24)
    return c


NAMES = {"index.html": "買い物・ファッション・ゲーム・マンガ・動画"}
SUBS = {"": "楽天・Yahoo!の価格とポイントを比べて、選ぶ手間を減らす", "manga": "無料で読めるマンガと、新刊の発売日",
        "video": "作品のあらすじと、見られるサービス", "game": "ゲームの価格と買えるお店・レビュー", "fashion": "人気の服を、値段と割引で比べる",
        "instagram": "Instagramの投稿で紹介した商品", "compare": "人気の商品を比べた記事"}


def package(t):
    """ゲームの作品ページの表紙（alt が「（パッケージ）」の画像）。切り抜き指定があれば同じ範囲。"""
    m = re.search(r"""(?:<span class=['"]gcrop[^'"]*['"] style=['"]aspect-ratio:([\d.]+)['"]>)?<img src=['"]([^'"]+)['"][^>]*? alt=['"][^'"]*（パッケージ）['"]([^>]*)>""", t)
    if not m:
        return None
    u = m.group(2).split("?")[0]
    c = re.search(r"width:([\d.]+)%;left:(-?[\d.]+)%;top:(-?[\d.]+)%", m.group(3))
    crop = [float(m.group(1))] + [float(v) for v in c.groups()] if m.group(1) and c else None
    return u, crop


def cut(im, crop):
    if not crop:
        return im
    ratio, width, left, top = crop
    dx = 100 / width
    dy = dx * im.width / (ratio * im.height)
    x0, y0 = -left / width, -top / 100 * dy
    return im.crop((round(x0 * im.width), round(y0 * im.height), round((x0 + dx) * im.width), round((y0 + dy) * im.height)))


def text_of(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def meta(t, rel):
    h = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S)
    ti = re.search(r"<title>(.*?)</title>", t, re.S)
    h1 = text_of(h.group(1)) if h else ""
    name = h1 or (text_of(ti.group(1)).split("｜")[0] if ti else rel)
    return NAMES.get(rel) or (name[1:-1] if name.startswith("『") and name.endswith("』") else name)


OLD_PROMO = ("bedroom/cabinet/cart10_1/s-00431-1",)   # 日付入りの宣伝文字がある写真（あとで古く見える）は使わない


def photo_urls(t):
    out = []
    for m in re.finditer(r"""<img [^>]*?src=['"]?(https?://[^'" >]+)""", t):
        u = m.group(1)
        if "rakuten" in u:
            u = u.split("?")[0]
        elif "yimg" not in u:
            continue
        if u not in out and not any(x in u for x in OLD_PROMO):
            out.append(u)
    return out


def hires_manga(u, title):
    sys.path.insert(0, str(HERE / "tools"))
    import mhires
    return mhires.hires(u, title)


def plan(rel, t):
    """(作り方, 引数, 元画像の一覧)。作らないページは None。"""
    title = meta(t, rel)
    og = re.search(r"""<meta[^>]*property=["']?og:image["']?[^>]*content=['"]([^'"]+)['"]""", t)
    og = og.group(1) if og else ""
    top = rel.split("/")[0]
    if top == "articles":
        # もともと専用の1200×630の画像があるページは、そのまま
        if "totalyamanote.jp/img/articles/" in og:
            return None
        urls = photo_urls(t)
        if len(urls) >= 3:
            return ("photos", (title, "人気の商品を、写真と値段で比べる"), urls[:8])
        return ("brand", (title, "選び方と、使い方の確認"), [])
    if re.match(r"(manga|video|game)/w/[^/]+\.html$", rel):
        if top == "manga":
            u = og if og.startswith("http") and "/img/og/" not in og else ""
            if not u:   # もう差し替え済み：前に使った表紙を使う
                u = ((SOURCES.get(rel) or {}).get("src") or [""])[0]
            if not u:
                m = re.search(r"""<img [^>]*?src=['"](https?://(?:thumbnail\.image\.rakuten|res\.booklive|m\.media-amazon)[^'"]+)""", t)
                u = m.group(1) if m else ""
            label, sub = "マンガ紹介", "あらすじ・登場人物・読者の声"
        elif top == "video":
            # 作品ページの上にある、その作品のポスターだけを使う（下の「あわせて見たい作品」の画像は使わない）
            pv = re.search(r"""<div class=pv>(?:<a [^>]*>)?<img [^>]*?src=['"]([^'"]+)['"]""", t)
            src = pv.group(1) if pv else ""
            if src.startswith("https://thumbnail.image.rakuten"):   # お店の商品画像（楽天ブックスのジャケット）をポスターにしている作品
                u = src.split("?")[0]
            else:
                m = re.search(r"img/posters/([^'\"?]+\.(?:webp|jpg|png))", src or t)
                u = "https://totalyamanote.jp/img/posters/" + m.group(1) if m else ""
            label, sub = "動画紹介", "あらすじ・見られるサービス"
        else:
            label, sub = "ゲーム紹介", "価格と買えるお店・レビュー"
            pk = package(t)
            if pk and pk[0].startswith("http"):
                return ("cover", (title, sub, label, pk[1]), [pk[0]])
            u = ""
        if u:
            return ("cover", (title, sub, label), [u])
    return ("brand", (title, SUBS.get(top, SUBS[""])), [])


def make(rel, force=False):
    t = (SITE / rel).read_text(encoding="utf-8")
    if "<!--redirect-->" in t or "</head>" not in t:
        return False
    p = plan(rel, t)
    # 商品の比較記事は、がつんと画像（img/articles/card-<名前>.jpg）をそのまま共有画像にする（2026-11-28）
    hero = SITE / "img" / "articles" / f"card-{Path(rel).stem}.jpg"
    if rel.startswith("articles/") and hero.exists():
        p = ("hero", (), [hashlib.md5(hero.read_bytes()).hexdigest()])
    if not p:
        return False
    kind, args, urls = p
    key = rel[:-5].replace("/", "__")
    dst = OUT / (key + ".jpg")
    sig = hashlib.md5(json.dumps([VER, kind, args, urls], ensure_ascii=False).encode()).hexdigest()
    if dst.exists() and not force and (SOURCES.get(rel) or {}).get("sig") == sig:
        return False
    if kind == "hero":
        q = Image.open(hero).convert("RGB").resize((1120, H), Image.LANCZOS)
        im = Image.new("RGB", (W, H), (24, 6, 12))
        im.paste(q, ((W - q.width) // 2, 0))
    elif kind == "photos":
        pics = []
        for u in urls:
            try:
                im = load(u)
            except Exception as e:
                print("  写真を読めず", u[-50:], str(e)[:50])
                continue
            if min(im.size) >= 368:   # 小さい写真は使わない
                pics.append(im)
            if len(pics) == 3:
                break
        im = photos_card(args[0], args[1], pics) if len(pics) >= 2 else brand_card(args[0], args[1])
    elif kind == "cover":
        u = urls[0]
        if rel.startswith("manga/"):
            u = u.replace("/thumbnail/2L.jpg", "/thumbnail/X.jpg")   # ブックライブは大きい表紙がある
            u = hires_manga(u, args[0])
        pic = load(u)
        if len(args) > 3:
            pic = cut(pic, args[3])
        im = cover_card(args[0], args[1], args[2], pic)
    else:
        im = brand_card(*args)
    OUT.mkdir(parents=True, exist_ok=True)
    im.save(dst, quality=90, optimize=True, progressive=True)
    SOURCES[rel] = {"sig": sig, "src": urls}
    return True


try:
    SOURCES = json.loads(SRC.read_text(encoding="utf-8"))
except (FileNotFoundError, json.JSONDecodeError):
    SOURCES = {}


def pages():
    for p in sorted(glob.glob(str(SITE / "**" / "*.html"), recursive=True)):
        rel = str(Path(p).relative_to(SITE))
        if rel.startswith("bot/") or Path(p).name.startswith("google"):
            continue
        yield rel


def stock_cards():
    """これから公開するマンガ（ストック）の画像は、公開日より前に作っておく。"""
    try:
        d = json.loads((SITE / "bot/manga/data/manga_stock.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return 0
    n = 0
    for w in (d.values() if isinstance(d, dict) else d):
        if not isinstance(w, dict) or not w.get("title_id") or not w.get("covers"):
            continue
        rel = "manga/w/%s.html" % w["title_id"]
        dst = OUT / (rel[:-5].replace("/", "__") + ".jpg")
        if (SITE / rel).exists() or dst.exists():
            continue
        try:
            u = str(w["covers"].get("1", "")).split("?")[0]
            if u:
                im = cover_card(w["title"], "あらすじ・登場人物・読者の声", "マンガ紹介", load(hires_manga(u, w["title"])))
                OUT.mkdir(parents=True, exist_ok=True)
                im.save(dst, quality=90, optimize=True, progressive=True)
                n += 1
        except Exception as e:
            print("作れず（ストック）", rel, str(e)[:100])
    return n


if __name__ == "__main__":
    force = "--force" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1:] if "--only" in sys.argv else None
    n = 0
    for rel in (only or pages()):
        try:
            n += bool(make(rel, force))
        except Exception as e:
            print("作れず", rel, str(e)[:100])
    if not only:
        n += stock_cards()
    SRC.write_text(json.dumps(SOURCES, ensure_ascii=False, indent=1), encoding="utf-8")
    print("リンク画像を作成", n, "枚")

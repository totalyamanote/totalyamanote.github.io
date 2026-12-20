# -*- coding: utf-8 -*-
"""全ページに「あわせて読みたい」（似たページへの内部リンク）を入れる（2026-12-20 持ち主「いい葬儀・いいお墓の強い施策を全ページに」）。
- 似たページ＝同じフォルダの中で、題名の言葉が近いもの（6本）＋ そのフォルダの一覧ページ。
- <!--seo-rel-->…<!--/seo-rel--> を本文の終わり（</main>の前）に1つだけ入れる。何度実行しても同じ。
- 元に戻す：python bot/seo_boost.py --remove
- 検索に載せないページ（noindex）・ページ内容が無い下書きは、入れない・リンク先にもしない。
使い方：python bot/seo_boost.py [サイトのフォルダ]
"""
import io
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = ("bot/", ".git/", "instagram/", "img/", "drafts/", "data/", "out/")
SKIP_FILES = {"404.html", "about.html", "privacy.html", "compare-method.html", "recent.html", "index.html"}
MARK = re.compile(r"<!--seo-rel-->.*?<!--/seo-rel-->", re.S)
# 比較記事の商品写真を大きく（2026-12-20 持ち主「画像が見づらい。大きめに全部」）。<!--imgboost-->…<!--/imgboost--> を head の最後に1つ。
# 選び方ガイド ↔ 関連する商品・比較ページ（相互に内部リンク。2026-12-20）
GUIDE_OF = {
    "articles/fukubukuro-2027.html": "fukubukuro-erabikata", "articles/osechi.html": "osechi-erabikata", "articles/christmas-cake.html": "christmas-cake-erabikata",
    "game/index.html": "switch2-soft-erabikata", "video/index.html": "unext-mihoudai-chigai", "manga/index.html": "manga-muryou-sagashikata",
    "articles/down-jackets.html": "down-jacket-erabikata", "articles/ladies-down-jackets.html": "down-jacket-erabikata", "articles/humidifier.html": "humidifier-erabikata",
    "articles/drum-washer.html": "drum-washer-erabikata", "fashion/knit.html": "knit-sozai-erabikata", "fashion/cardigan.html": "knit-sozai-erabikata",
    "fashion/boots.html": "boots-erabikata", "fashion/wallet.html": "wallet-erabikata", "fashion/sneaker.html": "sneaker-size-erabikata", "sale.html": "super-sale-kaikata",
}
IMG = re.compile(r"<!--imgboost-->.*?<!--/imgboost-->", re.S)
IMG_CSS = ("<!--imgboost--><style>"
           ".pkb img,.rkb img,.kdt img{width:116px!important;height:116px!important}"
           ".pkb a{grid-template-columns:116px 1fr!important}.rkb a{grid-template-columns:40px 116px 1fr!important}"
           ".kdt li,.kdt .row{grid-template-columns:116px 1fr!important}"
           ".tyrow img{width:84px!important;height:84px!important}"
           ".wimg{width:120px!important;height:120px!important}.svgrid .wimg{width:96px!important;height:96px!important}"
           ".item img{height:200px!important}"
           "</style><!--/imgboost-->")


def title_of(h):
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    t = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    t = re.sub(r"[｜|].*$", "", t).strip()
    t = re.sub(r"【[^】]*】", "", t).strip()
    t = re.sub(r"(の配信は|の漫画|漫画の試し読み|の試し読み).*$", "", t).strip() or t
    return t[:40]


def grams(t):
    t = re.sub(r"[\s・、。！？!?（）()「」『』/]", "", t)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def main(site, remove=False):
    site = Path(site).resolve()
    pages = {}
    for p in sorted(site.rglob("*.html")):
        rel = p.relative_to(site).as_posix()
        if rel.startswith(SKIP_DIRS) or "google" in rel:
            continue
        pages[rel] = p
    info, texts = {}, {}
    for rel, p in pages.items():
        h = p.read_text(encoding="utf-8", errors="ignore")
        texts[rel] = h
        if "noindex" in h[:4000] or "<h1" not in h:
            continue
        info[rel] = (title_of(h), grams(title_of(h)))
    done = 0
    for rel, h in texts.items():
        base = IMG.sub("", MARK.sub("", h))
        if not remove and (rel.startswith("articles/") or rel.startswith("compare/")) and "</head>" in base and "noindex" not in base[:4000]:
            base = base.replace("</head>", IMG_CSS + "</head>", 1)
        if remove:
            new = base
        elif rel in SKIP_FILES or rel.rsplit("/", 1)[-1] == "index.html" and False or rel not in info or "</main>" not in base:
            new = base
        else:
            d = rel.rsplit("/", 1)[0] if "/" in rel else ""
            sib = [r for r in info if r != rel and (r.rsplit("/", 1)[0] if "/" in r else "") == d and r.rsplit("/", 1)[-1] != "index.html"]
            me = info[rel][1]
            sc = sorted(sib, key=lambda r: (-(len(me & info[r][1]) / max(1, len(me | info[r][1]))), r))
            pick = sc[:6]
            idx = (d + "/index.html") if d else None
            links = "".join(f"<li style='margin:4px 0'><a href='/{r}'>{info[r][0]}</a></li>" for r in pick)
            gs = GUIDE_OF.get(rel)
            if gs and (site / "guide" / f"{gs}.html").exists():
                links = f"<li style='margin:4px 0'><a href='/guide/{gs}.html'><b>選び方ガイド：{info.get('guide/' + gs + '.html', (gs,))[0]}</b></a></li>" + links
            if idx and idx in info and idx != rel:
                links += f"<li style='margin:4px 0'><a href='/{idx}'>{info[idx][0]}（一覧）</a></li>"
            if not pick:
                new = base
            else:
                blk = ("<!--seo-rel--><section aria-label='あわせて読みたい' style='margin:28px 0 8px'><h2 style='font-size:17px;margin:0 0 8px'>あわせて読みたい</h2>"
                       f"<ul style='margin:0;padding-left:20px;font-size:14px;line-height:1.8;overflow-wrap:anywhere'>{links}</ul></section><!--/seo-rel-->")
                new = base.replace("</main>", blk + "</main>", 1)
        if new != h:
            pages[rel].write_text(new, encoding="utf-8")
            done += 1
    print(f"seo_boost {'削除' if remove else '更新'} {done}件")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0] if a else Path(__file__).resolve().parent.parent, "--remove" in sys.argv)

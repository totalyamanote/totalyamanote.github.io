# -*- coding: utf-8 -*-
"""選び方・知識ガイド（guide/*.html）を、bot/data/guides_src/*.json から作る（2026-12-20 持ち主「いい葬儀・いいお墓の強い所を全部まねて」）。
- 外枠（head・ヘッダー・フッター）は articles/airpods-vs-pro.html を型にする。中身は 先読み3点・目次・見出しごとの本文と表・よくある質問・関連ページ。
- 記事は事実だけ（体験談・出典のない数字は書かない）。検索用の印（Article・FAQPage・パンくず）つき。
- 何度実行しても同じ。元に戻す：guide/ を消して sitemap から外す（python bot/gen_guides.py --remove）。
"""
import html as H
import io
import json
import re
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITE = BASE.parent
SRC = BASE / "data" / "guides_src"
SKEL = SITE / "articles" / "airpods-vs-pro.html"
URL = "https://totalyamanote.jp/"
esc = H.escape


def skeleton():
    t = SKEL.read_text(encoding="utf-8")
    i = t.index("<p class=pr>")
    j = t.index("<!--ftr-->")
    head, tail = t[:i], t[j:]
    head = re.sub(r"<!--imgboost-->.*?<!--/imgboost-->", "", head, flags=re.S)
    head = re.sub(r"<meta property=og:image content='[^']*'>", "", head)
    head = re.sub(r"<!--ogsize-->.*?<!--/ogsize-->", "", head, flags=re.S)
    head = re.sub(r"<script type=application/ld\+json>.*?</script>", "", head, flags=re.S)
    tail = re.sub(r"<!--seo-rel-->.*?<!--/seo-rel-->", "", tail, flags=re.S)
    return head, tail


def page(g, head, tail, all_g):
    slug = g["slug"]
    url = f"{URL}guide/{slug}.html"
    d = datetime.now()
    day = d.strftime("%Y-%m-%d")
    title = g["title"] + "｜やまのて"
    head = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(title)}</title>", head, 1, re.S)
    head = re.sub(r"<meta name=description content=\"[^\"]*\">", lambda m: f"<meta name=description content=\"{esc(g['desc'])}\">", head, 1)
    head = re.sub(r"<meta property=og:title content=\"[^\"]*\">", lambda m: f"<meta property=og:title content=\"{esc(title)}\">", head, 1)
    head = re.sub(r"<meta property=og:url content='[^']*'>", f"<meta property=og:url content='{url}'>", head, 1)
    head = re.sub(r"<link rel=canonical href='[^']*'>", f"<link rel=canonical href='{url}'>", head, 1)
    nav = (f"<nav class=bc aria-label='パンくず'><a href='../index.html'>トップ</a> › <a href='index.html'>選び方ガイド</a> › {esc(g['h1'])}</nav>")
    head = re.sub(r"<nav class=bc.*?</nav>", lambda m: nav, head, 1, re.S)
    faq = g.get("faq", [])
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": g["title"], "datePublished": day, "dateModified": day,
           "author": {"@type": "Person", "name": "やまのて管理人", "url": URL + "about.html"},
           "publisher": {"@type": "Organization", "name": "やまのて", "url": URL}, "mainEntityOfPage": url},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "トップ", "item": URL},
              {"@type": "ListItem", "position": 2, "name": "選び方ガイド", "item": URL + "guide/index.html"},
              {"@type": "ListItem", "position": 3, "name": g["h1"], "item": url}]}]
    if faq:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}} for x in faq]})
    head = head.replace("</head>", "".join(f"<script type=application/ld+json>{json.dumps(o, ensure_ascii=False)}</script>" for o in ld) + "</head>", 1)
    P = "margin:0 0 10px;font-size:15px;line-height:1.9;overflow-wrap:anywhere"
    body = ("<p class=pr>PR｜このページはアフィリエイト広告を利用しています。</p>"
            f"<h1>{esc(g['h1'])}</h1><!--upd--><p class=note style='font-size:12px;color:#665d55'>更新日：{day}　文：やまのて管理人（<a href='../about.html'>運営者情報</a>）</p><!--/upd-->")
    lead = "".join(f"<li style='margin:4px 0'>{esc(x)}</li>" for x in g.get("lead", []))
    body += (f"<div style='border:2px solid #bf0000;border-radius:14px;padding:10px 14px;margin:12px 0'><b>先読み（この記事の要点）</b><ul style='margin:6px 0 0;padding-left:20px;font-size:15px;line-height:1.8'>{lead}</ul></div>")
    toc = "".join(f"<li><a href='#s{i}'>{esc(s['h2'])}</a></li>" for i, s in enumerate(g["sections"], 1))
    if faq:
        toc += "<li><a href='#faq'>よくある質問</a></li>"
    body += f"<nav aria-label='目次' style='border:1px solid #e7e5e4;border-radius:12px;padding:8px 14px;margin:10px 0'><b>目次</b><ol style='margin:4px 0 0;padding-left:22px;font-size:14px;line-height:1.9'>{toc}</ol></nav>"
    for i, s in enumerate(g["sections"], 1):
        body += f"<h2 id=s{i} style='font-size:19px;margin:28px 0 10px'>{esc(s['h2'])}</h2>"
        for pa in s.get("paras", []):
            body += f"<p style='{P}'>{esc(pa)}</p>"
        if s.get("bullets"):
            body += "<ul style='margin:0 0 12px;padding-left:20px;font-size:15px;line-height:1.9'>" + "".join(f"<li style='margin:3px 0'>{esc(b)}</li>" for b in s["bullets"]) + "</ul>"
        tb = s.get("table")
        if tb and tb.get("rows"):
            th = "".join(f"<th style='padding:7px 8px;text-align:left;background:#faf7f2;border-bottom:1px solid #e2d6c6'>{esc(c)}</th>" for c in tb["head"])
            tr = "".join("<tr>" + "".join(f"<td style='padding:7px 8px;border-bottom:1px solid #eee;vertical-align:top'>{esc(c)}</td>" for c in r) + "</tr>" for r in tb["rows"])
            body += f"<div style='overflow-x:auto;margin:6px 0 14px'><table style='border-collapse:collapse;font-size:14px;width:100%;min-width:420px'><tr>{th}</tr>{tr}</table></div>"
    if faq:
        body += "<h2 id=faq style='font-size:19px;margin:28px 0 10px'>よくある質問</h2>" + "".join(
            f"<h3 style='font-size:16px;margin:14px 0 4px'>{esc(x['q'])}</h3><p style='{P}'>{esc(x['a'])}</p>" for x in faq)
    ok = [x for x in g.get("links", []) if (SITE / "guide" / x["href"]).resolve().exists() or (SITE / x["href"].replace("../", "", 1)).exists()]
    if ok:
        body += "<h2 style='font-size:19px;margin:28px 0 10px'>この記事に関連するページ</h2><ul style='margin:0;padding-left:20px;font-size:15px;line-height:2'>" + "".join(
            f"<li><a href='{esc(x['href'])}'>{esc(x['text'])}</a></li>" for x in ok) + "</ul>"
    body += "<p class=note style='font-size:12px;color:#665d55;margin-top:20px'>この記事は一般的な知識をまとめたものです。商品の仕様・価格・条件は変わるので、買う前に各商品ページ・公式ページで確認してください。</p>"
    return head + body + tail


def index_page(gs, head, tail):
    url = URL + "guide/index.html"
    title = "選び方ガイド｜買う前に知っておきたい基準まとめ｜やまのて"
    desc = f"福袋・おせち・ゲーム・ダウン・ブーツなど、買う前に知っておきたい選び方の基準を{len(gs)}本まとめました。表とチェックリストつき。"
    head = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(title)}</title>", head, 1, re.S)
    head = re.sub(r"<meta name=description content=\"[^\"]*\">", lambda m: f"<meta name=description content=\"{esc(desc)}\">", head, 1)
    head = re.sub(r"<meta property=og:title content=\"[^\"]*\">", lambda m: f"<meta property=og:title content=\"{esc(title)}\">", head, 1)
    head = re.sub(r"<meta property=og:url content='[^']*'>", f"<meta property=og:url content='{url}'>", head, 1)
    head = re.sub(r"<link rel=canonical href='[^']*'>", f"<link rel=canonical href='{url}'>", head, 1)
    head = re.sub(r"<nav class=bc.*?</nav>", lambda m: "<nav class=bc aria-label='パンくず'><a href='../index.html'>トップ</a> › 選び方ガイド</nav>", head, 1, re.S)
    lis = "".join(f"<li style='margin:10px 0'><a href='{g['slug']}.html' style='font-weight:800;font-size:16px'>{esc(g['title'])}</a><br><span style='font-size:13px;color:#665d55'>{esc(g['desc'])}</span></li>" for g in gs)
    body = (f"<p class=pr>PR｜このページはアフィリエイト広告を利用しています。</p><h1>選び方ガイド</h1><!--upd--><p class=note style='font-size:12px;color:#665d55'>更新日：{datetime.now().strftime('%Y-%m-%d')}　文：やまのて管理人（<a href='../about.html'>運営者情報</a>）</p><!--/upd-->"
            f"<p style='font-size:15px;line-height:1.9'>買う前に知っておくと失敗しにくい、選び方の基準をまとめました。どの記事も、先読み・表・チェックリストつきです。</p><ul style='padding-left:20px'>{lis}</ul>")
    return head + body + tail


def main(remove=False):
    out = SITE / "guide"
    sm = SITE / "sitemap.xml"
    s = sm.read_text(encoding="utf-8")
    s = re.sub(r"\s*<url><loc>https://totalyamanote\.jp/guide/[^<]*</loc>.*?</url>", "", s, flags=re.S)
    if remove:
        for f in out.glob("*.html"):
            f.unlink()
        sm.write_text(s, encoding="utf-8")
        print("guide 削除")
        return
    gs = []
    for f in sorted(SRC.glob("*.json")):
        try:
            g = json.loads(f.read_text(encoding="utf-8"))
            assert g["slug"] and g["title"] and g["sections"]
            gs.append(g)
        except Exception as e:
            print("読めない", f.name, e)
    out.mkdir(exist_ok=True)
    keep = {g['slug'] + '.html' for g in gs} | {'index.html'}
    for f in out.glob('*.html'):   # 元データから外した記事は、ページも消す
        if f.name not in keep:
            f.unlink()
    head, tail = skeleton()
    d = datetime.now().strftime("%Y-%m-%d")
    locs = []
    for g in gs:
        (out / f"{g['slug']}.html").write_text(page(g, head, tail, gs), encoding="utf-8")
        locs.append(f"guide/{g['slug']}.html")
    (out / "index.html").write_text(index_page(gs, head, tail), encoding="utf-8")
    locs.append("guide/index.html")
    add = "".join(f"\n<url><loc>{URL}{p}</loc><lastmod>{d}</lastmod></url>" for p in locs)
    s = s.replace("</urlset>", add + "\n</urlset>", 1)
    sm.write_text(s, encoding="utf-8")
    print(f"guide {len(gs)}本＋一覧")


if __name__ == "__main__":
    main("--remove" in sys.argv)

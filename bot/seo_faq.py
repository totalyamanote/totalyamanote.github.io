# -*- coding: utf-8 -*-
"""動画・ゲーム・マンガのページに、ページ自身の情報だけで作る「よくある質問」と、検索用の質問の印（FAQPage）を入れる（2026-12-20 持ち主「いい葬儀・いいお墓の施策を全ページに」）。
- 動画（video/w）・ゲーム（game/w）：ページにある表・価格・キャスト・評価から質問と答えを作って、見える形で追加（<!--seo-faq-->〜<!--/seo-faq-->）。
- マンガなど、すでに「Q. … A. …」が見えているページ：見える中身をそのまま質問の印にだけ追加（<!--seo-faqld-->〜<!--/seo-faqld-->）。
- ページに無い情報は書かない。FAQPage がもうあるページは触らない。何度実行しても同じ。
- 元に戻す：python bot/seo_faq.py --remove
"""
import html as H
import io
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = ("bot/", ".git/", "instagram/", "img/", "drafts/", "data/", "out/")
MARK = re.compile(r"<!--seo-faq-->.*?<!--/seo-faq-->|<!--seo-faqld-->.*?<!--/seo-faqld-->", re.S)


def tx(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def table(h, cls):
    m = re.search(rf"<table class={cls}>(.*?)</table>", h, re.S)
    d = {}
    if m:
        for k, v in re.findall(r"<th>(.*?)</th><td>(.*?)</td>", m.group(1), re.S):
            d[tx(k)] = tx(v)
    return d


def video_qa(h, T):
    qa = []
    m = re.search(r"の配信状況</h2><div class=vbox><ul><li>(.*?)</li>", h, re.S)
    if m:
        qa.append((f"{T}はU-NEXTで見放題ですか？", tx(m.group(1))))
    cast = re.findall(r"<b>([^<]+)</b><small>声の出演：([^<]+)</small>", h)
    if cast:
        qa.append((f"{T}の声優（キャスト）は誰ですか？", "主な声の出演は、" + "、".join(f"{r}（{n}）" for r, n in cast[:6]) + "です。"))
    t = table(h, "vtbl")
    bits = [f"{k}は{t[k]}" for k in ("種類", "公開・放送", "話数") if t.get(k)]
    if bits:
        qa.append((f"{T}はいつの作品で、何話ありますか？", "、".join(bits) + "です。"))
    r = re.search(r"<b>([\d.]+)</b><span class=mx>/ 5</span></div><div class=rvsrc>([^<]+)</div>", h)
    if r:
        qa.append((f"{T}の評価は？", f"{tx(r.group(2))}の評価は5点満点で{r.group(1)}です。"))
    return qa


def game_qa(h, T):
    qa = []
    pr = [(tx(a), tx(b)) for a, b in re.findall(r"<a class=[ry][^>]*>([^<]+)<small>([^<]*\d[^<]*)</small></a>", h)]
    if pr:
        qa.append((f"{T}の価格はいくらですか？", "、".join(f"{a}で{b}" for a, b in pr) + "です。価格は変わるので、購入前に各店のページで確認してください。"))
    t = table(h, "gt")
    bits = [f"{k}は{t[k]}" for k in ("対応機種", "発売日", "発売元") if t.get(k)]
    if bits:
        qa.append((f"{T}の対応機種と発売日は？", "、".join(bits) + "です。"))
    bits = [f"プレイ人数は{t['プレイ人数']}" for _ in [0] if t.get("プレイ人数")] + ([f"対象年齢は{t['対象年齢']}"] if t.get("対象年齢") else [])
    if bits:
        qa.append((f"{T}は何人で遊べますか？", "、".join(bits) + "です。"))
    m = re.search(r"<b>([\d.]+)</b>.{0,200}?(楽天・Yahoo!の合計・[\d,]+件)", h, re.S)
    if m:
        qa.append((f"{T}の評価は？", f"{m.group(2)}で、5点満点中{m.group(1)}です。"))
    return qa


def visible_qa(h):
    m = re.search(r"<h2[^>]*>よくある質問</h2>(.*?)(?=<h2|$)", h, re.S)
    if not m:
        return []
    t = tx(m.group(1))
    out = []
    for q, a in re.findall(r"Q\.\s*(.+?)\s*A\.\s*(.+?)(?=\s*Q\.|\s*[❓🏪]|$)", t):
        if len(a) > 8:
            out.append((q.strip(), a.strip()))
    return out


def ld(qa):
    o = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    return "<script type=application/ld+json>" + json.dumps(o, ensure_ascii=False) + "</script>"


def put(h, blk):
    if "<!--seo-rel-->" in h:
        return h.replace("<!--seo-rel-->", blk + "<!--seo-rel-->", 1)
    return h.replace("</main>", blk + "</main>", 1) if "</main>" in h else h


def main(site, remove=False):
    site = Path(site).resolve()
    n = 0
    for p in sorted(site.rglob("*.html")):
        rel = p.relative_to(site).as_posix()
        if rel.startswith(SKIP_DIRS) or "google" in rel:
            continue
        h = p.read_text(encoding="utf-8", errors="ignore")
        base = MARK.sub("", h)
        new = base
        if not remove and "noindex" not in base[:4000] and "FAQPage" not in base and "<h1" in base:
            m = re.search(r"<h1[^>]*>(.*?)</h1>", base, re.S)
            T = tx(m.group(1)) if m else ""
            if rel.startswith("video/w/"):
                qa = video_qa(base, T)
            elif rel.startswith("game/w/"):
                qa = game_qa(base, T)
            else:
                qa = []
            if len(qa) >= 2:
                blk = ("<!--seo-faq--><section aria-label='よくある質問' style='margin:26px 0 8px'><h2 style='font-size:17px;margin:0 0 6px'>" + H.escape(T) + "のよくある質問</h2>"
                       + "".join(f"<h3 style='font-size:15px;margin:12px 0 3px'>{H.escape(q)}</h3><p style='margin:0 0 4px;font-size:14px;line-height:1.8'>{H.escape(a)}</p>" for q, a in qa)
                       + ld(qa) + "</section><!--/seo-faq-->")
                new = put(base, blk)
            else:
                vq = visible_qa(base)
                if len(vq) >= 1:
                    new = base.replace("</head>", "<!--seo-faqld-->" + ld(vq) + "<!--/seo-faqld--></head>", 1) if "</head>" in base else base
        if new != h:
            p.write_text(new, encoding="utf-8")
            n += 1
    print(f"seo_faq {'削除' if remove else '更新'} {n}件")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0] if a else Path(__file__).resolve().parent.parent, "--remove" in sys.argv)

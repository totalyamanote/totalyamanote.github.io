"""比較記事の中の、お店（楽天・Yahoo!ショッピング）への素のリンクを、同じ記事にある同じ行き先の広告リンクに差し替える。
（2026-11-30 点検で発見：出典の欄の商品ページ・セールページへのリンクに広告の目印が無く、そこから買われても成果にならなかった）

同じ記事の中に同じ行き先の広告リンクがあるものだけを直す（新しい広告リンクは作らない）。何度実行しても同じ。
毎回の仕上げ（ga.py）で通るので、記事を作り直しても戻らない。
使い方：python3 bot/source_links.py [サイトのフォルダ]
"""
import html
import re
import sys
import urllib.parse
from pathlib import Path

SHOPS = {"item.rakuten.co.jp", "books.rakuten.co.jp", "event.rakuten.co.jp", "store.shopping.yahoo.co.jp", "shopping.yahoo.co.jp"}
TAG = re.compile(r"<a\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>")
HREF = re.compile(r"(\shref=)(\"[^\"]*\"|'[^']*'|[^\s>\"']+)")
REL = re.compile(r"\srel=(\"[^\"]*\"|'[^']*'|[^\s>\"']+)")


def _val(raw):
    return html.unescape(raw[1:-1] if raw[:1] in "\"'" else raw)


def _key(u):
    p = urllib.parse.urlsplit(u)
    return (p.netloc + p.path).rstrip("/").lower()


def clean(t):
    ads = {}
    for tag in TAG.findall(t):
        m = HREF.search(tag)
        if not m:
            continue
        u = _val(m[2])
        host = urllib.parse.urlsplit(u).netloc
        if host == "hb.afl.rakuten.co.jp" or host.endswith("valuecommerce.com"):
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
            dest = (q.get("pc") or q.get("vc_url") or [""])[0]
            if dest:
                ads.setdefault(_key(dest), u)

    def swap(m):
        tag = m[0]
        h = HREF.search(tag)
        if not h:
            return tag
        u = _val(h[2])
        if urllib.parse.urlsplit(u).netloc not in SHOPS or _key(u) not in ads:
            return tag
        tag = tag[:h.start()] + h[1] + '"' + html.escape(ads[_key(u)], quote=True) + '"' + tag[h.end():]
        rel = ' rel="sponsored nofollow noopener"'
        return REL.sub(rel, tag, count=1) if REL.search(tag) else tag[:-1] + rel + ">"

    return TAG.sub(swap, t)


def apply(root="."):
    n = 0
    for f in sorted((Path(root) / "articles").glob("*.html")):
        t = f.read_text(encoding="utf-8")
        u = clean(t)
        if u != t:
            f.write_text(u, encoding="utf-8")
            n += 1
    return n


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1])
    print("お店への素のリンクを広告リンクにした", apply(root), "ページ")

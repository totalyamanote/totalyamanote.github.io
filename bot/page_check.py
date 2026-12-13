"""その日に増えたページの点検（毎晩 GitHub Actions で動く。Claudeは使わない）。2026-12-14
点検：title・description の有無と重複、h1 が1つ、canonical が自分のURL、sitemap に入っているか、
広告リンクの rel=sponsored と見出しより上の PR 表記、サイト内リンク切れ、画像の alt。
使い方：python3 bot/page_check.py [--hours 24] [ページ ...]   問題があれば一覧を出して終了コード1。
"""
import argparse, collections, html, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://totalyamanote.jp/"
AFF = re.compile(r"hb\.afl\.rakuten|valuecommerce|px\.a8\.net|linksynergy|accesstrade|amazon\.co\.jp/[^'\" ]*tag=|af\.moshimo")
SKIP = ("bot/", "drafts/", "google", "node_modules/")


def site_pages():
    for f in sorted(ROOT.rglob("*.html")):
        rel = f.relative_to(ROOT).as_posix()
        if not rel.startswith(SKIP) and not rel.startswith("."):
            yield rel


def new_pages(hours):
    out = subprocess.run(["git", "-C", str(ROOT), "log", f"--since={hours} hours ago", "--diff-filter=A",
                          "--name-only", "--format=", "--", "*.html"], capture_output=True, text=True).stdout
    return sorted({p for p in out.split() if (ROOT / p).exists() and not p.startswith(SKIP)})


def head_of(t):
    return t[:t.find("<body")] if "<body" in t else t[:8000]


def meta(t):
    ti = re.search(r"<title>(.*?)</title>", t, re.S)
    d = re.search(r"""<meta name=["']?description["']? content=["']([^"']*)""", t)
    return (html.unescape(ti.group(1)).strip() if ti else ""), (html.unescape(d.group(1)).strip() if d else "")


def check(p, t, sitemap, titles, descs):
    I = []
    if "<!--redirect-->" in t:
        return I
    noidx = "noindex" in head_of(t)
    ti, d = meta(t)
    if not ti:
        I.append("titleなし")
    elif len(titles[ti]) > 1:
        I.append("title重複（" + "、".join(x for x in titles[ti] if x != p)[:120] + "）")
    if not d:
        I.append("descriptionなし")
    elif len(descs[d]) > 1:
        I.append("description重複（" + "、".join(x for x in descs[d] if x != p)[:120] + "）")
    h1 = len(re.findall(r"<h1[ >]", t))
    if h1 != 1:
        I.append(f"h1が{h1}個")
    url = BASE + ("" if p == "index.html" else p)
    if not noidx:
        c = re.search(r"""rel=["']?canonical["']? href=["']?([^"' >]+)""", t)
        if not c:
            I.append("canonicalなし")
        elif c.group(1) not in (url, url.removesuffix("index.html")):
            I.append(f"canonicalが別のURL（{c.group(1)}）")
        if f"<loc>{url}</loc>" not in sitemap and f"<loc>{url.removesuffix('index.html')}</loc>" not in sitemap:
            I.append("sitemapにない")
    imgs = re.findall(r"<img\b[^>]*>", t)
    na = sum(1 for i in imgs if not re.search(r"""\balt=(["'])[^"']+\1|\balt=[^\s"'>]+""", i))
    if na:
        I.append(f"altなしの画像 {na}枚")
    links = re.findall(r"<a\b([^>]*)>", t)
    affs = [l for l in links if AFF.search(l)]
    bad = sum(1 for l in affs if "sponsored" not in l)
    if bad:
        I.append(f"広告リンクにsponsoredなし {bad}本")
    if affs:
        body = t[t.find("<body"):] if "<body" in t else t
        k = body.find("<h1")
        if "PR" not in (body[:k] if k >= 0 else body):
            I.append("広告があるのにPR表記が見出しより上にない")
    for l in links:
        h = re.search(r"""href=["']?([^"' >]+)""", l)
        if not h:
            continue
        h = h.group(1)
        if h.startswith(("http", "#", "mailto", "javascript", "tel:", "//")):
            continue
        path = h.split("#")[0].split("?")[0]
        if not path:
            continue
        tgt = path.lstrip("/") if path.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(p), path))
        tgt = tgt or "index.html"
        fp = ROOT / tgt
        if tgt.endswith("/") or fp.is_dir():
            fp = fp / "index.html"
        if not fp.exists():
            I.append(f"リンク切れ {h}")
    return list(dict.fromkeys(I))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("pages", nargs="*")
    a = ap.parse_args()
    targets = a.pages or new_pages(a.hours)
    if not targets:
        print(f"直近{a.hours}時間に増えたページはありません")
        return 0
    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    titles, descs, texts = collections.defaultdict(list), collections.defaultdict(list), {}
    for p in site_pages():
        t = (ROOT / p).read_text(encoding="utf-8", errors="replace")
        texts[p] = t
        if "noindex" in head_of(t) or "<!--redirect-->" in t:
            continue
        ti, d = meta(t)
        titles[ti].append(p)
        if d:
            descs[d].append(p)
    n, lines = 0, []
    for p in targets:
        I = check(p, texts.get(p) or (ROOT / p).read_text(encoding="utf-8", errors="replace"), sitemap, titles, descs)
        if I:
            n += 1
            lines.append(f"- {BASE}{p} … " + " / ".join(I))
    print(f"点検したページ {len(targets)}・問題あり {n}")
    print("\n".join(lines))
    if lines:
        Path(os.environ.get("RUNNER_TEMP", "/tmp"), "page_check.md").write_text(
            f"点検したページ {len(targets)}・問題あり {n}\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())

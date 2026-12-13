"""公開チェックの自動点検（PUBLISH_CHECKLIST.md の機械で確かめられる部分）。2026-11-22 持ち主「新しいページができるたびに、Googleの作法で、コンソール等の対応を必ず。ルール化して厳守」。
- 全ページの名札（title / description / og:url / canonical）が自ページのものか、重複titleがないか
- GA4タグ・サイトマップ・（記事は）サイト内検索に載っているか
- Search Console に登録リクエスト済み（data/gsc_requested.json）か → 未リクエストの新ページを出す（1日7〜10本ずつ処理）
使い方: python3 tools/publish_audit.py   （問題があれば終了コード1）
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SITE = HERE / "site"
BASE = "https://totalyamanote.jp/"
SKIP = ("bot/", ".github/", "node_modules/", "img/", "assets/")
NOINDEX_OK = {"sabon.html", "secondstreet.html", "recent.html", "booklive-free.html", "404.html"}


def main():
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8") if (SITE / "sitemap.xml").exists() else ""
    si = (SITE / "search-index.json").read_text(encoding="utf-8") if (SITE / "search-index.json").exists() else ""
    gsc = json.loads((HERE / "data" / "gsc_requested.json").read_text(encoding="utf-8"))
    done = set()
    for v in list(gsc.get("requested", {}).values()) + [gsc.get("already_indexed", [])]:
        for u in (v if isinstance(v, list) else []):
            done.add(re.sub(r"^https?://[^/]+/", "", u))
    seo = json.loads((HERE / "data" / "seo_targets.json").read_text(encoding="utf-8")) if (HERE / "data" / "seo_targets.json").exists() else {}
    problems, pending, titles = [], [], {}
    for f in sorted(SITE.rglob("*.html")):
        rel = f.relative_to(SITE).as_posix()
        if rel.startswith(SKIP) or f.name.startswith("google") or "<!--redirect-->" in f.read_text(encoding="utf-8", errors="ignore")[:3000]:
            continue
        t = f.read_text(encoding="utf-8", errors="ignore")
        url = BASE + rel
        noindex = "noindex" in t[:8000]
        m = re.search(r"<link rel=canonical href='([^']+)'", t)
        ti = re.search(r"<title>(.*?)</title>", t, re.S)
        if not noindex:
            if not m or m.group(1) not in (url, url.replace("index.html", "")):
                problems.append(f"{rel}: canonicalが自ページでない（{m.group(1) if m else 'なし'}）")
            if not ti:
                problems.append(f"{rel}: titleなし")
            else:
                titles.setdefault(ti.group(1), []).append(rel)
            if rel.startswith("articles/") and "class=hbar" not in t:
                problems.append(f"{rel}: 上のメニュー（ヘッダー）がない＝サイトから出られない（gen_hub.py を実行して、そのページの分を残す）")
            if "G-KMYVSH7X05" not in t:
                problems.append(f"{rel}: GA4タグなし")
            if rel not in sm and url not in sm and f.name not in NOINDEX_OK:
                problems.append(f"{rel}: サイトマップに載っていない")
            if rel.startswith("articles/") and f.name not in si:
                problems.append(f"{rel}: サイト内検索に載っていない")
            ogt = re.search(r"<meta property=og:title content=\"([^\"]*)\"", t)
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", t, re.S)   # 検索用の題名（<title>）を長くした記事は、og:title が同じページの見出し（短い名前）なら正しい（2026-11-29 の指示）
            own = (ti.group(1) if ti else "") + "\n" + (re.sub(r"<[^>]+>", "", h1.group(1)) if h1 else "")
            if ogt and ti and re.sub(r"[｜|].*$", "", ogt.group(1)).strip()[:12] not in re.sub(r"[ \t]+", " ", own):
                problems.append(f"{rel}: og:titleがtitleと違う（他ページの名札が残っている疑い）")
            if rel not in seo and (rel.startswith("articles/") or rel.startswith("manga/") or rel in ("index.html", "sale.html")):
                problems.append(f"{rel}: 狙う検索の言葉が未設定（data/seo_targets.json）")
            if rel not in done and rel.startswith(("articles/", "manga/w/", "manga/theme/", "video/w/", "video/theme/", "game/w/")):   # 動画・ゲームも（2026-11-27）
                pending.append(rel)
    # 記事の代表画像（関連カード・トップのカード）が他の記事と同じでないか（使い回し禁止・持ち主2026-11-22）
    hero = json.loads((HERE / "data" / "article_hero.json").read_text(encoding="utf-8")) if (HERE / "data" / "article_hero.json").exists() else {}
    imgs = {}
    for f in sorted((SITE / "articles").glob("*.html")):
        tt = f.read_text(encoding="utf-8", errors="ignore")
        im = hero.get(f.name) or next((m.group(1) for m in re.finditer(r"<img [^>]*?src=['\"]?([^'\" >]+)", tt) if "img/brand" not in m.group(1)), "")
        imgs.setdefault(im, []).append(f.name)
    for im, fs in imgs.items():
        if im and len(fs) > 1:
            problems.append(f"代表画像が使い回し: {fs}（data/article_hero.json に専用画像を設定）")
    for ti, fs in titles.items():
        if len(fs) > 1 and not all(x.startswith("manga/theme/") for x in fs):
            problems.append(f"titleが重複: {fs}")
    print(f"点検の問題 {len(problems)} 件")
    for p in problems:
        print(" -", p)
    print(f"Search Console未リクエストの新ページ {len(pending)} 本（割り当て超過が出るまで登録リクエスト）")
    for p in pending[:30]:
        print("   ", BASE + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

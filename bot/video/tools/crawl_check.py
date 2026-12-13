"""回遊点検：公開中のサイトをトップから実際にリンクでたどる（Google・Bingのロボットと同じ動き）。
- 全ページが 200 で開くか／トップから何クリックで行けるか（深さ）／サイトマップのページに全部たどり着けるか／各ページのリンク数。
結果：data/crawl_check.json
"""
import collections, json, re, sys, urllib.request, html
from urllib.parse import urljoin, urlparse
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
B = "https://totalyamanote.jp/"
UA = {"User-Agent": "Mozilla/5.0 (compatible; yamanote-crawl-check/1.0)"}

def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r:
            return r.status, r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return 0, ""

def norm(u):
    p = urlparse(u)
    path = p.path
    if path.endswith("/"): path += "index.html"
    return B.rstrip("/") + path

depth = {norm(B): 0}; q = collections.deque([norm(B)]); status = {}; outl = {}; inl = collections.Counter()
while q:
    u = q.popleft(); st, t = get(u); status[u] = st
    if st != 200 or "noindex" in t[:6000]: outl[u] = 0; continue
    links = set()
    for h in re.findall(r"href=['\"]([^'\"#][^'\"]*)['\"]", t):
        v = urljoin(u, html.unescape(h))
        if not v.startswith(B) or re.search(r"\.(png|jpg|xml|txt|ico|css|js)(\?|$)", v): continue
        v = norm(v.split("?")[0]); links.add(v)
    outl[u] = len(links)
    for v in links:
        inl[v] += 1
        if v not in depth:
            depth[v] = depth[u] + 1; q.append(v)
sm = [norm(x) for x in re.findall(r"<loc>([^<]+)</loc>", get(B + "sitemap.xml")[1])]
bad = {u: s for u, s in status.items() if s != 200}
unreached = [u for u in sm if u not in depth]
deep = {u: d for u, d in depth.items() if d > 3 and u in sm}
res = {"pages_crawled": len(status), "bad_status": bad, "sitemap_pages": len(sm), "unreached_from_top": unreached,
       "deeper_than_3_clicks": deep, "max_depth": max(depth.values()), "depth": {u.replace(B, "/"): d for u, d in sorted(depth.items(), key=lambda x: x[1])},
       "inbound_links": {u.replace(B, "/"): inl[u] for u in sm}}
(HERE / "data" / "crawl_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"巡回 {len(status)}ページ／開けない {len(bad)}／サイトマップ {len(sm)}ページ中 トップからたどれない {len(unreached)}／4クリック以上 {len(deep)}／最大の深さ {res['max_depth']}")
for u, s in bad.items(): print("  ×", s, u)
for u in unreached: print("  たどれない", u)
low = sorted(((v, k) for k, v in res["inbound_links"].items()))[:6]
print("  内部リンクが少ないページ:", low)

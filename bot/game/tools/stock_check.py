"""サイトの商品ページ（楽天市場・Yahoo!ショッピング・楽天ブックス）の在庫を調べる（2026-11-29 持ち主「どこにもなくなった商品は、商品入れ替え」）。
広告リンクはたどらず、行き先の商品ページだけを開く。Amazonは開かない。結果は data/stock_check.json。
使い方：/usr/bin/python3 tools/stock_check.py"""
import collections, concurrent.futures as cf, html, json, re, threading, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

H = Path(__file__).resolve().parent.parent
S = H / "site"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36", "Accept-Language": "ja"}
HOSTS = ("item.rakuten.co.jp", "store.shopping.yahoo.co.jp", "books.rakuten.co.jp")


def dest_of(u):
    p = urllib.parse.urlsplit(u)
    if p.netloc in ("hb.afl.rakuten.co.jp", "ck.jp.ap.valuecommerce.com"):
        q = urllib.parse.parse_qs(p.query)
        u = (q.get("pc") or q.get("vc_url") or [""])[0]
        p = urllib.parse.urlsplit(u)
    if p.netloc not in HOSTS or "/search" in p.path:
        return ""
    if p.netloc == "store.shopping.yahoo.co.jp" and not p.path.endswith(".html"):
        return ""
    if p.netloc == "item.rakuten.co.jp" and len([x for x in p.path.split("/") if x]) < 2:
        return ""
    if p.netloc == "books.rakuten.co.jp" and not re.match(r"/(rb|rk)/", p.path):
        return ""
    return f"https://{p.netloc}{p.path}"


def collect():
    found = collections.defaultdict(lambda: collections.Counter())
    for f in S.rglob("*.html"):
        rel = f.relative_to(S).as_posix()
        if rel.startswith("bot/"):
            continue
        for m in re.finditer(r"""href=(?:"([^"]+)"|'([^']+)')""", f.read_text(encoding="utf-8")):
            d = dest_of(html.unescape(m[1] or m[2]))
            if d:
                found[d][rel] += 1
    return found


lock = threading.Lock()
last = collections.defaultdict(float)


def fetch(u):
    host = urllib.parse.urlsplit(u).netloc
    for i in range(4):
        with lock:
            wait = max(0, last[host] + 0.9 - time.time())
            last[host] = time.time() + wait
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                raw = r.read(1500000)
                for cs in ((r.headers.get_content_charset(),) if r.headers.get_content_charset() else ()) + ("euc-jp" if host != "store.shopping.yahoo.co.jp" else "utf-8", "utf-8", "cp932"):
                    try:
                        return r.status, raw.decode(cs)
                    except (UnicodeDecodeError, LookupError):
                        continue
                return r.status, raw.decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and i < 3:
                time.sleep(5 + i * 8)
                continue
            return e.code, ""
        except Exception as e:  # noqa: BLE001
            if i < 2:
                time.sleep(3)
                continue
            return 0, str(e)[:80]


def state(u):
    st, t = fetch(u)
    if st in (404, 410):
        return "なくなった", f"{st}"
    if st != 200:
        return "調べられない", f"{st}"
    title = html.unescape((re.search(r"<title[^>]*>(.*?)</title>", t, re.S) or [0, ""])[1]).strip()
    if "item.rakuten.co.jp" in u:
        av = re.search(r'itemprop="availability" content="https?://schema.org/(\w+)"', t)
        so = re.search(r"'soldout':\[(\d)\]", t)
        if so:   # 検索側の「売り切れ」の印を優先する（ヤマダなどは meta が OutOfStock でも買える・2026-11-29）
            return ("売り切れ" if so[1] == "1" else "あり"), title[:80] + ("｜metaは在庫なし" if av and av[1] != "InStock" and so[1] == "0" else "")
        if av:
            return ("売り切れ" if av[1] in ("OutOfStock", "SoldOut", "Discontinued") else "あり"), title[:80]
    elif "store.shopping" in u:
        av = re.search(r'"availability":"https?://schema.org/(\w+)"', t)
        sale = re.search(r'"isOnSale":(true|false)', t)
        stk = re.findall(r'"stock":\{"isAvailable":(true|false)', t)   # 色・サイズごとに並ぶ。全部なしのときだけ売り切れ
        if (av and av[1] in ("OutOfStock", "SoldOut", "Discontinued")) or (sale and sale[1] == "false") or (stk and "true" not in stk):
            return "売り切れ", title[:80]
        if av or stk:
            return "あり", title[:80]
    else:
        body = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
        m = re.search(r"ご注文できない商品|販売を終了しました|この商品は現在お取り扱いできません|在庫切れ", body)
        return ("売り切れ", m[0] + "｜" + title[:60]) if m else ("あり", title[:80])
    if re.search(r"ページが表示できません|ページが見つかりません|お探しのページ|現在ご利用いただけません", t[:200000]):
        return "なくなった", title[:80]
    return "調べられない", title[:80]


def main():
    found = collect()
    print("調べる商品ページ", len(found), collections.Counter(urllib.parse.urlsplit(u).netloc for u in found), flush=True)
    res = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for i, (u, r) in enumerate(zip(found, ex.map(state, found)), 1):
            res[u] = {"state": r[0], "why": r[1], "pages": dict(found[u])}
            if i % 100 == 0:
                print(i, flush=True)
    (H / "data/stock_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(collections.Counter(v["state"] for v in res.values()))
    for u, v in res.items():
        if v["state"] != "あり":
            print(v["state"], "|", u, "|", list(v["pages"])[:3], "|", v["why"][:50])


if __name__ == "__main__":
    main()

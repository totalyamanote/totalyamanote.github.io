"""公開前のリンク点検：サイト内の購入・読むボタン（外部リンク）が、ちゃんと開くかを確かめる。
- 楽天・Kobo（hb.afl）／バリューコマース（ck.jp.ap）は、広告リンクはたどらず、行き先（pc= / vc_url=）のページが 200 で開くかを確かめる。
- Amazon は curl では確かめられない（503）ので、形式（/dp/ASIN10桁・tag付き）だけ確認。中身はChromeで抜き取り確認する。
結果：data/link_check.json。壊れたリンクがあれば一覧を出して終了コード1。
"""
import concurrent.futures as cf
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SITE = HERE / "site"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
PAT = re.compile(r"href=['\"](https?://(?:hb\.afl\.rakuten\.co\.jp|ck\.jp\.ap\.valuecommerce\.com|www\.amazon\.co\.jp)[^'\"]+)['\"]")
NG_TEXT = re.compile(r"ページが見つかりません|お探しのページは見つかりませんでした|この商品は現在お取り扱いできません|販売を終了")


def check(u):
    if "amazon.co.jp" in u:
        if re.search(r"/s\?k=[^&]+&i=digital-text&tag=", u):   # この巻のKindleページが未確認の本のシリーズ検索（2026-11-28 持ち主「ボタンないのは、つける」）
            return u, True, "Kindleのシリーズ検索（形式OK）"
        if "/s?k=" in u:
            return u, False, "検索結果へのリンク（同じ商品ではない）"
        if re.search(r"/kindle-dbs/|/gp/goldbox|/gp/bestsellers/fashion/|/blackfriday|/events/", u):
            return u, True, "Amazonの案内ページ"
        ok = bool(re.search(r"/dp/[A-Z0-9]{10}\?tag=", u))
        return u, ok, "形式OK" if ok else "形式NG"
    # ★広告リンク（楽天・バリューコマース）はたどらない（2026-11-26）。
    #   たどると自分のクリックとして数えられ、規約違反（機械的クリック）になりうる。行き先のページだけを直接確かめる。
    qs = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
    dest = (qs.get("pc") or qs.get("vc_url") or [""])[0]
    host = urllib.parse.urlsplit(dest).netloc
    if not dest.startswith("http") or host.endswith(("hb.afl.rakuten.co.jp", "valuecommerce.com")):
        return u, True, "行き先の指定なし（形式のみ・未確認）"
    try:
        import time
        for _try in range(3):
            try:
                req = urllib.request.Request(dest, headers=UA)
                with urllib.request.urlopen(req, timeout=25) as r:
                    body = r.read(200000).decode("utf-8", "ignore")
                    final = r.geturl()
                    break
            except urllib.error.HTTPError as e:
                if e.code in (429, 503) and _try < 2:
                    time.sleep(3 + _try * 4)
                    continue
                raise
        if NG_TEXT.search(body):
            return u, False, f"中身が見つからない表示 {final[:80]}"
        return u, True, f"200 {final[:80]}"
    except Exception as e:
        # ブックライブは機械からの直接アクセスを 403 で断る（Chromeでは開く。2026-11-26確認）。壊れ扱いにせず、Chromeで抜き取り確認する
        if host == "booklive.jp" and getattr(e, "code", None) == 403:
            return u, True, "ブックライブは自動確認不可（403）・Chromeで確認"
        return u, False, str(e)[:80]


def main(paths=None):
    files = [Path(p).resolve() for p in paths] if paths else [f for f in SITE.rglob("*.html") if not f.relative_to(SITE).as_posix().startswith("bot/")]
    urls = {}
    for f in files:
        for m in PAT.finditer(f.read_text(encoding="utf-8")):
            urls.setdefault(html.unescape(m.group(1)), set()).add(f.relative_to(SITE).as_posix())
    bad = []
    with cf.ThreadPoolExecutor(8) as ex:
        for u, ok, why in ex.map(check, list(urls)):
            if not ok:
                bad.append({"url": u, "why": why, "pages": sorted(urls[u])[:5]})
    (HERE / "data" / "link_check.json").write_text(json.dumps({"checked": len(urls), "bad": bad}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"リンク点検：{len(urls)}本中、開けない {len(bad)}本")
    for b in bad[:30]:
        print("  ×", b["why"], "|", b["pages"][0], "|", b["url"][:110])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or None))

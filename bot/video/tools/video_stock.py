"""動画の候補（ストック）を集める：Filmarksの「U-NEXTで見られる」一覧から、平均4.0以上の映画・ドラマ・アニメ。
（2026-11-27 持ち主「フィルムマークで4.0以上の映画ドラマアニメを、ストックとしてたくさん収集して、どんどん追加」）

使い方：python3 tools/video_stock.py new [年ごとのページ数（既定20）]   ← ふだんはこちら（今年と去年の新作を先に）
        python3 tools/video_stock.py [一覧のページ数（既定30）]       （全部の年の人気作）
出力：data/video_stock.json（レビュー数の多い順）。作品ページはここから順に作る（U-NEXTで配信状況と放送局を確かめてから）。
- すでに載せた作品、U-NEXTが訴求を禁止している日テレ・TBS・FODの作品欄に一致する作品は入れない。
- 公開されている一覧と作品ページだけを、1秒あけて読む。レビュー本文は読まない。
"""
import datetime
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import gen_video as g  # noqa: E402

OUT = HERE / "data" / "video_stock.json"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
LISTS = (("映画", "list"), ("ドラマ", "list-drama"), ("アニメ", "list-anime"))
MIN_SCORE, MIN_COUNT = 4.0, 200   # 件数は200件以上（2026-11-27 持ち主）
# U-NEXTのガイドラインで訴求できない作品（日テレ/TBS/FOD欄のほか）
BANNED = ("アボンリー", "大草原の小さな家", "三銃士", "刑事フォイル", "ゲーム・オブ・スローンズ", "ハウス・オブ・ザ・ドラゴン")


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "ignore")


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def known():
    """すでに載せた作品の（U-NEXTの番号, 題名）。"""
    sids, names = set(), set()
    for f in ("unext_dramas", "unext_movies", "unext_anime_tv"):
        for x in json.loads((HERE / "data" / f"{f}.json").read_text(encoding="utf-8")):
            sids.add(g._sid(x.get("title_url")))
            names.add(g._norm_t(x["title"]))
    for t in json.loads((HERE / "data" / "unext_titles.json").read_text(encoding="utf-8"))["titles"]:
        names.add(g._norm_t(t["title"]))
    return sids, names


def banned(title):
    if any(b in title for b in BANNED):
        return True
    try:
        g.ng_guard([title])
    except SystemExit:
        return True
    return False


def cards(page):
    out = []
    for block in page.split("p-content-cassette__action--marks")[0:]:
        pass
    parts = re.split(r'(?=<h3 class="p-content-cassette__title">)', page)
    for i in range(1, len(parts)):
        before, b = parts[i - 1][-4000:], parts[i]
        title = text(re.match(r'<h3 class="p-content-cassette__title">(.*?)</h3>', b, re.S).group(1))
        score = re.search(r'c-rating__score">([\d.]+)<', b)
        sid = re.findall(r"video\.unext\.jp/[^\"]*?(SID\d+)", before)
        work = re.search(r'p-content-cassette__readmore" href="(/(?:movies|dramas|animes)/[\d/]+)', b)
        label = re.search(r'c-vod-service-types__label[^"]*">([^<]+)<', b)
        date = re.search(r"公開日：</h4><span>(\d{4})年", b)
        country = re.findall(r'/country/\d+">([^<]+)<', b)
        genre = re.findall(r'/genre/\d+">([^<]+)<', b)
        out.append({"title": title, "score": float(score.group(1)) if score else 0.0, "sid": sid[-1] if sid else "",
                    "work": work.group(1).split("?")[0] if work else "", "status": label.group(1).strip() if label else "",
                    "year": date.group(1) if date else "", "country": country[:3], "genre": genre[:4]})
    return out


def unext_row(page):
    """作品の「配信サービス一覧」から、U-NEXTの（配信状況, 作品番号）。無ければ ("", "")。"""
    for row in re.findall(r'<tr class="c-table__row">.*?</tr>', page, re.S):
        if 'alt="U-NEXT"' in row:
            cells = [text(c) for c in re.findall(r'<td class="c-table__item">(.*?)</td>', row, re.S)]
            sid = re.search(r"(SID\d+)", row)
            return (cells[1] if len(cells) > 1 else ""), (sid.group(1) if sid else "")
    return "", ""


def newest(pages):
    """2026年・2025年の作品（年ごとの一覧）から、4.0以上・U-NEXT見放題。ストックに足して、新しい年を先に並べる。
    （2026-11-27 持ち主「古い作品は差別化が難しい。直近1年以内・今年と去年の新作を中心に」）"""
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"works": []}
    have = {x["sid"]: x for x in data["works"]}
    sids, names = known()
    seen = {x.get("work") for x in data["works"]}
    year_now = datetime.date.today().year
    for year in (year_now, year_now - 1):
        for cat, path in LISTS:
            for p in range(1, pages + 1):
                try:
                    cs = cards(get(f"https://filmarks.com/{path}/year/{year // 10 * 10}s/{year}?page={p}"))
                except Exception as e:
                    print("一覧を読めず", cat, year, p, str(e)[:60], flush=True)
                    break
                if not cs:
                    break
                for c in cs:
                    if c["score"] < MIN_SCORE or not c["work"] or c["work"] in seen or g._norm_t(c["title"]) in names or banned(c["title"]):
                        continue
                    seen.add(c["work"])
                    try:
                        w = get("https://filmarks.com" + c["work"])
                        m = re.search(r"レビュー数：([\d,]+)件\s*／\s*平均スコア：[★☆]*([\d.]+)点", w)
                        if not m or int(m.group(1).replace(",", "")) < MIN_COUNT or float(m.group(2)) < MIN_SCORE:
                            continue
                        status, sid = unext_row(get("https://filmarks.com" + c["work"] + "/vod"))
                    except Exception as e:
                        print("作品を読めず", c["title"], str(e)[:60], flush=True)
                        continue
                    if status != "見放題" or not sid or sid[3:] in sids:
                        continue
                    c.update(cat=cat, sid=sid, status=status, year=str(year), count=int(m.group(1).replace(",", "")), score=float(m.group(2)),
                             url="https://filmarks.com" + c["work"], found=datetime.date.today().isoformat())
                    have[sid] = c
                    print("新作", cat, year, c["score"], c["count"], c["title"], flush=True)
                data["works"] = sorted(have.values(), key=lambda x: (-int(x["year"] or 0) if (x.get("year") or "0") >= str(year_now - 1) else 0, -x["count"]))
                data["checked_at"] = datetime.date.today().isoformat()
                OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    n = [x for x in data["works"] if (x.get("year") or "") >= str(year_now - 1) and x["status"] == "見放題"]
    print("完了：今年と去年の作品", len(n), {c: sum(x["cat"] == c for x in n) for c, _ in LISTS})


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "new":
        return newest(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    pages = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    old = {x["sid"] or x["title"]: x for x in json.loads(OUT.read_text(encoding="utf-8"))["works"]} if OUT.exists() else {}
    sids, names = known()
    found = {}
    for cat, path in LISTS:
        empty = 0
        for p in range(1, pages + 1):
            try:
                cs = cards(get(f"https://filmarks.com/{path}/vod/unext?page={p}"))
            except Exception as e:
                print("一覧を読めず", cat, p, str(e)[:60], flush=True)
                empty += 1
                if empty >= 3:
                    break
                continue
            if not cs:
                break
            for c in cs:
                if c["score"] < MIN_SCORE or not c["work"] or not c["sid"]:
                    continue
                if c["sid"][3:] in sids or g._norm_t(c["title"]) in names or banned(c["title"]):
                    continue
                c["cat"] = cat
                found.setdefault(c["sid"], c)
            print(cat, p, "候補", len(found), flush=True)
    out = []
    for k, c in found.items():
        if k in old and old[k].get("count"):
            out.append(dict(old[k], **{x: c[x] for x in ("score", "status")}))
            continue
        try:
            w = get("https://filmarks.com" + c["work"])
            m = re.search(r"レビュー数：([\d,]+)件\s*／\s*平均スコア：[★☆]*([\d.]+)点", w)
        except Exception as e:
            print("作品ページを読めず", c["title"], str(e)[:60], flush=True)
            continue
        if not m:
            continue
        c["count"], c["score"] = int(m.group(1).replace(",", "")), float(m.group(2))
        if c["count"] >= MIN_COUNT and c["score"] >= MIN_SCORE:
            c["url"] = "https://filmarks.com" + c["work"]
            c["found"] = datetime.date.today().isoformat()
            out.append(c)
            if len(out) % 20 == 0:
                OUT.write_text(json.dumps({"checked_at": datetime.date.today().isoformat(), "works": sorted(out, key=lambda x: -x["count"])}, ensure_ascii=False, indent=1), encoding="utf-8")
                print("ストック", len(out), flush=True)
    OUT.write_text(json.dumps({"checked_at": datetime.date.today().isoformat(), "works": sorted(out, key=lambda x: -x["count"])}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("完了：ストック", len(out), "作品", {c: sum(x["cat"] == c for x in out) for c, _ in LISTS})


if __name__ == "__main__":
    main()

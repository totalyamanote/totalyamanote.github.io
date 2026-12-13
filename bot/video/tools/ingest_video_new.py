"""調査で集めた新作の材料（result.json と ポスター画像）を、動画サイトのデータに取り込む。

使い方：python3 tools/ingest_video_new.py <result.json> [...]  [--skip SID0000000 ...]  [--check]
- --check：取り込まず、足りない項目と画像の大きさだけを表示する。
- 取り込んだあとは python3 gen_video.py（訴求禁止欄との照合）→ gen_hub.py → gen_search.py → gen_seo.py。
- すでに載っている作品は足さない。作品は削除しない。
"""
import datetime
import json
import re
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import gen_video as g  # noqa: E402
from tools.fill_video import save_face  # noqa: E402

D = HERE / "data"
TODAY = datetime.date.today().isoformat()
KINDS = {"邦画": ("movies", "m-"), "洋画": ("movies", "m-"), "アニメ映画": ("movies", "m-"),
         "国内ドラマ": ("dramas", "d-"), "韓国ドラマ": ("dramas", "d-"), "海外ドラマ": ("dramas", "d-"),
         "テレビアニメ": ("anime_tv", "a-")}


def load(n):
    return json.loads((D / n).read_text(encoding="utf-8"))


def dump(n, v):
    (D / n).write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")


def problems(w):
    out = []
    for k in ("sid", "title", "kind", "status", "year", "synopsis", "oneliner", "hook", "characters", "poster_file", "poster_credit", "poster_page"):
        if not w.get(k):
            out.append("なし:" + k)
    if w.get("status") != "見放題":
        out.append("見放題でない")
    if w.get("kind") not in KINDS:
        out.append("種類が不明")
    if not 150 <= len(w.get("synopsis", "")) <= 340:
        out.append(f"あらすじ{len(w.get('synopsis', ''))}字")
    if len(w.get("hook") or []) != 2:
        out.append("続きが気になる文が2つでない")
    if not 2 <= len(w.get("characters") or []) <= 6:
        out.append(f"登場人物{len(w.get('characters') or [])}人")
    try:
        im = Image.open(w["poster_file"])
        if im.width < 450 or im.height < im.width * 1.25:
            out.append(f"画像の形{im.size}")
    except Exception as e:
        out.append("画像を開けない " + str(e)[:40])
    # 2026-11-27 持ち主「キャラクター画像やレビューが欠けた薄いままでは載せない」
    pics = [c for c in (w.get("characters") or []) if c.get("img_file") and Path(c["img_file"]).exists()]
    if len(pics) < 2:
        out.append(f"人物の画像{len(pics)}枚（2枚以上が必要）")
    r = w.get("review") or {}
    if not r.get("summary") or len(r.get("top") or []) < 3:
        out.append("視聴者の声（要約と3件）がない")
    # 2026-11-27 持ち主「こういう表記はもういらない」：調べたときのメモをページに出さない
    for k in ("seasons", "runtime", "original"):
        if re.search(r"表記|確認|ページ|Filmarks|SID\d|無料|入力", str(w.get(k) or "")):
            out.append(f"{k}に調査メモが入っている")
    return out


def main():
    args = sys.argv[1:]
    check = "--check" in args
    skip = set(args[args.index("--skip") + 1:]) if "--skip" in args else set()
    files = [a for a in args if a.endswith(".json")]
    stock = {x["sid"]: x for x in load("video_stock.json")["works"]}
    cast, posters, syn3, one, reviews, added = (load(n) for n in ("video_cast.json", "video_posters.json", "video_syn3.json", "video_oneliner.json", "video_reviews.json", "video_added.json"))
    lists = {k: load(f"unext_{k}.json") for k in ("movies", "dramas", "anime_tv")}
    have = {g._sid(x.get("title_url")) for v in lists.values() for x in v}
    new = []
    for f in files:
        for w in json.loads(Path(f).read_text(encoding="utf-8")).get("works", []):
            bad = problems(w)
            sid = w.get("sid", "")
            print(sid, w.get("title", "")[:30], w.get("year"), w.get("network", "")[:30], "|", "問題: " + "・".join(bad) if bad else "OK")
            if check or bad or sid in skip or sid[3:] in have:
                continue
            key, pre = KINDS[w["kind"]]
            slug = pre + sid[3:]
            try:
                g.ng_guard([w["title"]])
            except SystemExit as e:
                print("  訴求禁止欄に一致のため見送り", e)
                continue
            im = Image.open(w["poster_file"]).convert("RGB")
            im.thumbnail((800, 1200), Image.LANCZOS)
            im.save(HERE / "site" / "img" / "posters" / f"{slug}.webp", quality=86)
            posters[slug] = {"img": f"img/posters/{slug}.webp", "credit": w["poster_credit"], "page": w["poster_page"], "w": im.width, "h": im.height}
            lists[key].append({"title": w["title"], "kind": w["kind"], "status": w["status"], "year": str(w["year"]),
                               **({"runtime": w["runtime"]} if w.get("runtime") else {}), **({"seasons": w["seasons"]} if w.get("seasons") else {}),
                               "network": w.get("network", ""), "title_url": f"https://video.unext.jp/title/{sid}", "summary": w["synopsis"],
                               "original": w.get("original", ""), "checked_at": TODAY, "note": ""})
            chars = []
            for c in w["characters"]:
                item = {k: c.get(k, "") for k in ("name", "role", "actor")}
                if c.get("img_file") and Path(c["img_file"]).exists():
                    fn = f"img/vchars/{slug}_{re.sub(r'[^0-9A-Za-zぁ-んァ-ヶ一-龠ー]', '', c['name'])}.webp"
                    save_face(c["img_file"], HERE / "site" / fn)   # 透明な背景は薄い灰色に（黒くつぶれないように）
                    item.update(img=fn, credit=c.get("credit", "公式サイト"))
                chars.append(item)
            cast[slug] = {"synopsis": w["synopsis"], "characters": chars, "staff": w.get("staff", ""), "sources": w.get("checked", [])}
            syn3[slug] = w["hook"]
            one[slug] = w["oneliner"]
            s = stock.get(sid)
            if s:
                reviews[slug] = {"rating": {"score": s["score"], "max": 5, "count": s["count"], "source": "Filmarks", "url": s.get("url", ""), "date": s.get("found", TODAY)},
                                 "summary": w["review"]["summary"], "tags": w["review"].get("tags", []), "top": w["review"]["top"][:3], "checked": TODAY}
            added[slug] = TODAY
            have.add(sid[3:])
            new.append(slug)
    if not check:
        for k, v in lists.items():
            dump(f"unext_{k}.json", v)
        for n, v in (("video_cast.json", cast), ("video_posters.json", posters), ("video_syn3.json", syn3), ("video_oneliner.json", one), ("video_reviews.json", reviews), ("video_added.json", added)):
            dump(n, v)
        print("取り込み", len(new), "作品", " ".join(new))


if __name__ == "__main__":
    main()

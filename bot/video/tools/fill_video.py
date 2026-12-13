"""載せる前の作品に、登場人物の画像と視聴者の声を足す（result.json の形は ingest_video_new.py と同じ項目）。

使い方：python3 tools/fill_video.py <result.json> [...]
そろった作品（gen_video.complete）は、次の gen_video.py でページと一覧に出る。
"""
import datetime
import json
import re
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
D = HERE / "data"
TODAY = datetime.date.today().isoformat()


def load(n):
    return json.loads((D / n).read_text(encoding="utf-8"))


def save_face(src, dst):
    im = Image.open(src).convert("RGBA")
    bg = Image.new("RGBA", im.size, (244, 244, 245, 255))   # 透明な部分は、ページと同じ薄い灰色に
    bg.alpha_composite(im)
    out = bg.convert("RGB")
    out.thumbnail((600, 900), Image.LANCZOS)
    out.save(dst, quality=88)


def main():
    cast, reviews = load("video_cast.json"), load("video_reviews.json")
    for f in sys.argv[1:]:
        for w in json.loads(Path(f).read_text(encoding="utf-8"))["works"]:
            slug = w["slug"]
            chars = []
            for c in w.get("characters", []):
                item = {k: c.get(k) or "" for k in ("name", "role", "actor")}
                if c.get("img_file") and Path(c["img_file"]).exists():
                    fn = f"img/vchars/{slug}_{re.sub(r'[^0-9A-Za-zぁ-んァ-ヶ一-龠ー]', '', c['name'])}.webp"
                    save_face(c["img_file"], HERE / "site" / fn)
                    item.update(img=fn, credit=c.get("credit") or "公式サイト")
                chars.append(item)
            n = sum(1 for c in chars if c.get("img"))
            if chars:
                cast[slug]["characters"] = chars
            r = w.get("review") or {}
            if r.get("summary") and len(r.get("top") or []) >= 3:
                reviews.setdefault(slug, {}).update(summary=r["summary"], tags=r.get("tags", []), top=r["top"][:3], checked=TODAY)
            ok = n >= 3 and len((reviews.get(slug) or {}).get("top") or []) >= 3
            print(slug, "画像", n, "声", len((reviews.get(slug) or {}).get("top") or []), "→", "そろった" if ok else "まだ")
    for n, v in (("video_cast.json", cast), ("video_reviews.json", reviews)):
        (D / n).write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

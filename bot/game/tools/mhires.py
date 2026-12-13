"""マンガの小さい表紙を大きい公式の表紙に差し替える（og_cards.py 用）。"""
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent.parent


SITE = HERE / "site"


def load_img(src, base=SITE):
    if src.startswith("http"):
        if "thumbnail.image.rakuten" in src and "_ex=400x400" in src:
            try:
                req = urllib.request.Request(src.replace("_ex=400x400", "_ex=800x800"), headers={"User-Agent": "Mozilla/5.0"})
                return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGB")
            except Exception:
                pass
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
        return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGB")
    p = (base / src.lstrip("./")) if not src.startswith("/") else Path(src)
    if not p.exists():
        p = SITE / re.sub(r"^(\.\./)+", "", src)
    return Image.open(p).convert("RGB")


def hires(src, title=""):
    """マンガの小さい表紙（楽天Koboは300px）は、同じ1巻の大きい公式の表紙（楽天ブックスの紙の本）に差し替える。ほかの商品は、別の画像と取り違えないように差し替えない。"""
    try:
        if not src.startswith("http") or min(load_img(src).size) >= 700:
            return src
        sys.path.insert(0, str(HERE))
        if "rakutenkobo-ebooks" in src and title:
            from rakuten import Rakuten
            api = Rakuten(json.loads((HERE / "config.json").read_text(encoding="utf-8")))
            t = title.strip("『』 ")
            norm = lambda x: re.sub(r"[\s　・:：!！?？~〜～\-‐―()（）『』「」,，.．、。]", "", re.sub(r"[〜～~][^〜～~]+[〜～~]|[（(]コミック[）)]", "", x)).lower()
            for q in ({"title": t, "size": 9, "hits": 30, "sort": "sales"}, {"title": t, "size": 9, "hits": 30}, {"title": t, "hits": 30, "sort": "+releaseDate"}):
                for x in api._get("https://openapi.rakuten.co.jp/services/api/BooksBook/Search/20170404", q).get("Items", []):
                    x = x.get("Item", x)
                    n = norm(x.get("title", ""))
                    comic = any(g.startswith("001001") for g in str(x.get("booksGenreId", "")).split("/"))   # 小説版（文庫）の表紙を取り違えない（2026-11-27）
                    if comic and n in (norm(t) + "1", norm(t) + "01") and "番外" not in x.get("title", ""):
                        u = x.get("largeImageUrl", "").split("?")[0]
                        if u and min(load_img(u).size) >= 500:
                            return u
            return src
    except Exception as e:
        print("大きい画像を取れず", src[-40:], str(e)[:60])
    return src

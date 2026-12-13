"""アニメ公式サイトのキービジュアル（scratchpad/anime_kv/result_*.json）を、小さく保存して data/video_posters.json に登録する（キーはアニメの slug）。
SPY×FAMILY・キングダムは、画像の下部に古い放送告知の文字があるので、下の12%を切る。"""
import glob, json, os, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import gen_video as g
R = "/private/tmp/claude-501/-Users-owner/b32a212d-f544-4319-b1b8-d1acd32ed6ef/scratchpad/anime_kv/"
P = json.loads((HERE / "data" / "video_posters.json").read_text(encoding="utf-8"))
n = 0
for f in sorted(glob.glob(R + "result_*.json")):
    for r in json.load(open(f)):
        if not r.get("image_url") or not r.get("saved_file"):
            continue
        slug = next((v for k, v in g.SLUG.items() if r["title"].startswith(k[:6]) or k.startswith(r["title"][:6])), None)
        if not slug:
            continue
        sf = r["saved_file"] if os.path.exists(r["saved_file"]) else R + os.path.basename(r["saved_file"])
        if not os.path.exists(sf):
            continue
        im = Image.open(sf).convert("RGB")
        if slug in ("spy-family", "kingdom"):
            im = im.crop((0, 0, im.size[0], int(im.size[1] * 0.88)))
        im.thumbnail((480, 640))
        im.save(HERE / "site" / "img" / "posters" / f"{slug}.webp", quality=82)
        P[slug] = {"img": f"img/posters/{slug}.webp", "credit": (r.get("source_name") or "公式サイト") + "（アニメ公式）", "page": r.get("source_page", ""), "w": im.size[0], "h": im.size[1]}
        n += 1
(HERE / "data" / "video_posters.json").write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
print("アニメのキービジュアル", n, "作品")

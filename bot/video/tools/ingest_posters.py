"""公式サイトで集めた作品ポスター（scratchpad/posters/result_*.json）を、小さく保存して data/video_posters.json に登録する。
採用しないもの：解像度が低い・その作品のビジュアルでない（28 ウォーキング・デッド／29 FBI／30 名探偵モンク）。
画像は 横幅480px以内のwebp。出典（公式サイト名・ページURL）を必ず持たせる。"""
import glob, json, os, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import gen_video as g
R = "/private/tmp/claude-501/-Users-owner/b32a212d-f544-4319-b1b8-d1acd32ed6ef/scratchpad/posters/"
SKIP_NO = {7, 8, 15, 16, 28, 29, 30}
xs = g.load_extra()
n2s = {i: x["slug"] for i, x in enumerate(xs)}
out = {}
for f in sorted(glob.glob(R + "result_*.json")):
    for r in json.load(open(f)):
        no = int(r["no"])
        if no in SKIP_NO or not r.get("saved_file") or not r.get("image_url") or no not in n2s:
            continue
        sf = r["saved_file"]
        if not os.path.exists(sf):
            sf = R + os.path.basename(sf)
        if not os.path.exists(sf):
            continue
        im = Image.open(sf).convert("RGB")
        im.thumbnail((480, 640))
        slug = n2s[no]
        im.save(HERE / "site" / "img" / "posters" / f"{slug}.webp", quality=80)
        out[slug] = {"img": f"img/posters/{slug}.webp", "credit": r.get("source_name") or "公式サイト", "page": r.get("source_page", ""), "w": im.size[0], "h": im.size[1]}
(HERE / "data" / "video_posters.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("ポスター", len(out), "作品")

"""公式サイトで集めたアニメ映画のキャラ顔画像（scratchpad/faces/result_*.json）を小さく保存し、data/video_cast.json の登場人物に登録する。"""
import glob, json, os
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent.parent
R = "/private/tmp/claude-501/-Users-owner/b32a212d-f544-4319-b1b8-d1acd32ed6ef/scratchpad/faces/"
cast = json.loads((HERE / "data" / "video_cast.json").read_text(encoding="utf-8"))
n = 0
for f in sorted(glob.glob(R + "result_*.json")):
    for r in json.load(open(f)):
        if not r.get("saved_file") or not r.get("image_url"):
            continue
        sf = r["saved_file"] if os.path.exists(r["saved_file"]) else R + os.path.basename(r["saved_file"])
        if not os.path.exists(sf):
            continue
        slug = r["slug"]
        ch = next((c for c in cast.get(slug, {}).get("characters", []) if c["name"] == r["character"] or r["character"] in c["name"] or c["name"] in r["character"]), None)
        if not ch:
            continue
        im = Image.open(sf).convert("RGBA")
        if slug == "m-0159138":   # ハイキュー劇場版：名前の文字が左にあるカード型。右の人物の頭〜上半身だけ
            W0, H0 = im.size
            im = im.crop((int(W0 * 0.56), 0, int(W0 * 0.88), int(H0 * 0.38)))
        bb = im.getbbox()
        if bb:
            im = im.crop(bb)
        W, H = im.size
        if H > W * 1.25:   # 全身の立ち絵：顔まわりだけ切り出す
            im = im.crop((0, 0, W, int(W * 1.1)))
        elif W > H * 1.8:  # 横に長い場面写：中央を正方形気味に
            c = W // 2
            im = im.crop((max(0, c - int(H * 0.9)), 0, min(W, c + int(H * 0.9)), H))
        bg = Image.new("RGBA", im.size, (244, 244, 245, 255))
        bg.alpha_composite(im)
        im = bg.convert("RGB")
        im.thumbnail((240, 240))
        out = f"img/vchars/{slug}_{ch['name'][:6]}.webp".replace(" ", "")
        im.save(HERE / "site" / out, quality=82)
        ch["img"] = out
        ch["credit"] = r.get("source_name") or "公式サイト"
        n += 1
(HERE / "data" / "video_cast.json").write_text(json.dumps(cast, ensure_ascii=False, indent=1), encoding="utf-8")
print("顔画像", n, "人")

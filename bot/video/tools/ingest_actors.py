"""公式サイトで集めた実写の出演者写真（scratchpad/actors/result_*.json）を、確実なものだけ小さく保存して data/video_cast.json に登録する。
採用：信頼度「高」のもの。（名前と写真の対応が推定・並び順だけ・後のシーズンの姿・場面写真で別人が写るものは載せない）"""
import glob, json, os
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent.parent
R = "/private/tmp/claude-501/-Users-owner/b32a212d-f544-4319-b1b8-d1acd32ed6ef/scratchpad/actors/"
SKIP = {("d-0002474", None)}   # ウォーキング・デッド：写真が後のシーズンの姿のため載せない
cast = json.loads((HERE / "data" / "video_cast.json").read_text(encoding="utf-8"))
n = 0
SR = "/private/tmp/claude-501/-Users-owner/b32a212d-f544-4319-b1b8-d1acd32ed6ef/scratchpad/series/"
AB = "/private/tmp/claude-501/-Users-owner/b32a212d-f544-4319-b1b8-d1acd32ed6ef/scratchpad/abroad/"
P3 = "/private/tmp/claude-501/-Users-owner/b32a212d-f544-4319-b1b8-d1acd32ed6ef/scratchpad/posters3/"
for f in sorted(glob.glob(R + "result_*.json")) + sorted(glob.glob(P3 + "result_3.json")) + sorted(glob.glob(P3 + "result_2.json")) + sorted(glob.glob(AB + "result_*.json")) + sorted(glob.glob(SR + "result_*.json")) + sorted(glob.glob("/private/tmp/claude-501/-Users-owner/835cf2da-5900-43d7-8759-11f6e72e99c8/scratchpad/final4/" + "result_final4.json")) + sorted(glob.glob("/private/tmp/claude-501/-Users-owner/835cf2da-5900-43d7-8759-11f6e72e99c8/scratchpad/lead8/" + "result_lead8.json")) + sorted(glob.glob("/private/tmp/claude-501/-Users-owner/835cf2da-5900-43d7-8759-11f6e72e99c8/scratchpad/eiga/" + "result_eiga.json")):
    for r in json.load(open(f)):
        slug = r.get("slug")
        ok = (r.get("confidence") in (("高", "中") if r.get("source_name") == "映画.com" else ("高",)) and r.get("kind", "actor") != "poster") or slug in ("m-0044717", "m-0022034", "d-0028118")   # 中でも、役名・俳優名が画像と併記されているもの（ザ・ファブル相関図・ジョン・ウィック）は載せる
        if not r.get("image_url") or not ok or False or not r.get("saved_file") or "チン・ドンギ" in r.get("role", ""):
            continue
        sf = r["saved_file"] if os.path.exists(r["saved_file"]) else (R + os.path.basename(r["saved_file"]) if os.path.exists(R + os.path.basename(r["saved_file"])) else (P3 + os.path.basename(r["saved_file"]) if os.path.exists(P3 + os.path.basename(r["saved_file"])) else (AB + os.path.basename(r["saved_file"]) if os.path.exists(AB + os.path.basename(r["saved_file"])) else SR + os.path.basename(r["saved_file"]))))
        if not os.path.exists(sf):
            continue
        ch = next((c for c in cast.get(slug, {}).get("characters", []) if r["role"] in c["name"] or c["name"] in r["role"]), None)
        if not ch:
            continue
        im = Image.open(sf).convert("RGBA")
        _bb = im.getbbox()
        if _bb:
            im = im.crop(_bb)
        _bg = Image.new("RGBA", im.size, (244, 244, 245, 255))
        _bg.alpha_composite(im)
        im = _bg.convert("RGB")
        W, H = im.size
        if H > W * 1.05:       # 縦長の写真：顔のある上側を正方形に
            im = im.crop((0, 0, W, int(W * 1.0)))
        elif W > H * 1.5:      # 横長：中央を正方形に
            c = W // 2
            im = im.crop((max(0, c - H // 2), 0, min(W, c + H // 2), H))
        im.thumbnail((240, 240))
        out = f"img/vchars/{slug}_p{n}.webp"
        im.save(HERE / "site" / out, quality=82)
        ch["img"] = out
        ch["credit"] = (r.get("source_name") or "公式サイト") + (f"（{r['source_work']}の公式サイト）" if r.get("source_work") else "")
        if not ch.get("actor") and r.get("actor"):
            ch["actor"] = r["actor"]
        n += 1
(HERE / "data" / "video_cast.json").write_text(json.dumps(cast, ensure_ascii=False, indent=1), encoding="utf-8")
print("実写の写真", n, "人")

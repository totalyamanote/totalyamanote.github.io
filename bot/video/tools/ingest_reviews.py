"""視聴者の評価（星・件数）と声の要約（scratchpad/reviews/result_reviews_*.json）を data/video_reviews.json にまとめる。
採用：評価の数字は出どころ・取得日つきのものだけ。ネタバレ・個人名・本文の引用は入れない。"""
import glob, json, re
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
R = "/private/tmp/claude-501/-Users-owner/835cf2da-5900-43d7-8759-11f6e72e99c8/scratchpad/reviews/"
out = {}
for f in sorted(glob.glob(R + "result_reviews_*.json")):
    for r in json.load(open(f)):
        if not r.get("spoiler_checked"):
            continue
        if not (r.get("rating") or r.get("summary")):
            continue
        out[r["slug"]] = {k: r[k] for k in ("rating", "rating_alt", "summary", "tags") if r.get(k)}
(HERE / "data" / "video_reviews.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("評価・声", len(out), "作品")

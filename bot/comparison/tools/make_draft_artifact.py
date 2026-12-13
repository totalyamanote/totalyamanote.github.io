"""下書き記事（drafts/preview/articles/<slug>.html）を、スマホで見られる1枚のHTML（画像は埋め込み）にする。Artifact用。
使い方: python3 tools/make_draft_artifact.py <slug> <出力パス>"""
import re, sys, base64
from pathlib import Path
H = Path(__file__).resolve().parent.parent
slug, out = sys.argv[1], Path(sys.argv[2])
t = (H / "drafts/preview/articles" / f"{slug}.html").read_text(encoding="utf-8")
title = re.search(r"<title>(.*?)</title>", t).group(1)
styles = "".join(re.findall(r"<style[^>]*>.*?</style>", t[:t.index("<body>")], flags=re.S))
body = t[t.index("<main>") + 6:t.index("</main>")]
body = re.sub(r"<script.*?</script>", "", body, flags=re.S)
img = (H / "drafts/preview/img/articles" / f"{slug}.jpg").read_bytes()
uri = "data:image/jpeg;base64," + base64.b64encode(img).decode()
body = re.sub(r"<img src='https://totalyamanote\.jp/img/articles/[^']+'", f"<img src='{uri}'", body)
body = body.replace("class=mhero", "class=mhero loading=lazy")
# 外部の商品画像（楽天のサムネイルなど）も、Artifactでは読み込めないので、小さくして埋め込む
import urllib.request, io
from PIL import Image
def inline(m):
    u = m.group(2)
    try:
        raw = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read()
        im = Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((220, 220)); b = io.BytesIO(); im.save(b, "JPEG", quality=80)
        return m.group(1) + "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode() + m.group(3)
    except Exception as e:
        print("画像を埋め込めず", u[:60], e); return m.group(0)
body = re.sub(r"(<img[^>]*?\bsrc=')(https://[^']+)(')", inline, body)
# 公式サイトへのリンクは別タブで開くので、そのまま残す
doc = (f"<title>下書き：{title[:28]}</title><meta name=\"claude:viewport-fit-sides\" content=\"cover\">{styles}"
       "<style>body{padding-block:8px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));background:var(--bg);color:var(--fg);max-width:860px;margin-inline:auto}"
       ".draftbar{background:#fff3cd;color:#5c4400;border:1px solid #e0b84a;border-radius:10px;padding:8px 12px;font-size:13px;margin:8px 0}</style>"
       "<div class=draftbar>📝 公開前の下書きです（まだサイトには載っていません）。内容を確認して、OKなら公開します。</div>" + body)
out.parent.mkdir(parents=True, exist_ok=True); out.write_text(doc, encoding="utf-8"); print(len(doc))

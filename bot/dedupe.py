"""重複した文の削除（2026-12-16 持ち主「重複した文は削除してよい。文章は極力削り、図・キャラ・表で」）。
bot/data/dedupe.json の {slug: [{"old": 元のHTMLの一部, "new": 置き換え後（空なら削除）, "why": 理由}, ...]} を記事に当てる。
・何度回しても同じ結果（oldが無ければ何もしない）。生成側（mascot*.py）が作り直した後に毎回かける。
・"op":"edgebox_dup" は、各サービスの『💡 他にない強み・特長』の箱が、比較表の下の『サービスごとの「他にない強み」』と
  完全に同じ中身のときだけ削除する（ちがうときは触らない）。
削る前に事実が別の場所に残っていることを確かめてから、このファイルに足す（数字・条件・出典・価格・ボタンは削らない）。"""
import json, os, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
SPECS = BASE / "data" / "dedupe.json"

EDGE_RE = re.compile(r"<div class=edgebox data-sv=1><b class=t>💡 他にない強み・特徴</b>((?:(?!</div>).)*)</div>", re.S)


def _edgebox_dup(t):
    """各サービスの箱の中身（チップ＋一文）が、ほかの場所（比較表の下の一覧）にも同じ形であるときだけ削除"""
    out, last, n = "", 0, 0
    for m in EDGE_RE.finditer(t):
        body = m.group(1)
        others = t[:m.start()] + t[m.end():]
        if body and body in others:
            out += t[last:m.start()]
            last = m.end()
            n += 1
    return out + t[last:], n


def apply(slug, site=None):
    site = Path(site) if site else SITE
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    path = site / "articles" / f"{slug}.html"
    if slug not in specs or not path.exists():
        return 0
    t0 = t = path.read_text(encoding="utf-8")
    n = 0
    for op in specs[slug]:
        if op.get("op") == "edgebox_dup":
            t, k = _edgebox_dup(t)
            n += k
            continue
        old, new = op["old"], op.get("new", "")
        if old in t and not (new and new in t):   # 置き換え後がすでにあるときは何もしない（何度回しても同じ）
            t = t.replace(old, new)
            n += 1
    if t != t0:
        path.write_text(t, encoding="utf-8")
    return n


def apply_all(site=None):
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    return {s: apply(s, site) for s in specs if not s.startswith("_")}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for s in sys.argv[1:]:
            print(s, apply(s))
    else:
        print(apply_all())

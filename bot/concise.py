"""長い説明を短くする（2026-12-16 持ち主「文章は極力減らし、図・キャラ・表で」「端的に」）。
bot/data/concise.json の
  _scope : 対象の記事（図・キャラ入りの比較記事）
  _re    : 全記事に当てる言い回しの置き換え（正規表現。何度回しても同じ結果になる形にしてある）
  slugs  : {記事: [{old, new}]}  1か所ずつの書き換え（old は本文の文字そのまま。構造化データ(JSON-LD)の同じ文字も一緒に変わる）
を記事に当てる。生成側（rank_box・run_daily・gen_*.py・mascot*.py）が元の長い文を作り直しても、
bot/visual_apply.py の最後（dedupe の後）で毎回これをかけるので戻らない。
数字・価格・日付・条件・出典・ボタンは削らない（置き換えは言い回しだけ）。"""
import json, os, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
SPECS = BASE / "data" / "concise.json"


def _load():
    return json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}


def apply(slug, site=None, specs=None):
    site = Path(site) if site else SITE
    specs = specs or _load()
    path = site / "articles" / f"{slug}.html"
    if not path.exists():
        return 0
    t0 = t = path.read_text(encoding="utf-8")
    n = 0
    if slug in specs.get("_scope", []):
        for r in specs.get("_re", []):
            t, k = re.subn(r["re"], r["to"], t)
            n += k
    for op in specs.get("slugs", {}).get(slug, []):
        old, new = op["old"], op["new"]
        if old in t:
            t = t.replace(old, new)
            n += 1
    if t != t0:
        path.write_text(t, encoding="utf-8")
    return n


def apply_all(site=None):
    specs = _load()
    slugs = list(dict.fromkeys(list(specs.get("_scope", [])) + list(specs.get("slugs", {}))))
    return {s: apply(s, site, specs) for s in slugs}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for s in sys.argv[1:]:
            print(s, apply(s))
    else:
        print(apply_all())

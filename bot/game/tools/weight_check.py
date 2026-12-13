"""一覧ページが携帯（高精細の画面）で重くないかを見る（2026-12-01 持ち主「トップ重たくない？画像開くの遅い」「直した作業 ルール化しといて」）。
使い方：/usr/bin/python3 tools/weight_check.py        問題があれば「重い：…」を出して終了コード1。
見るもの：サイトの手元の画像だけ。横537px（携帯の一覧の写真）で選ばれる版の重さ。
基準：1枚180KB以下・最初の4枚で500KB以下・1ページ合計4,000KB以下。超えたら tools/img_light.py を回して作り直す。"""
import os
import re
import sys
import urllib.parse
from pathlib import Path

S = Path(__file__).resolve().parent.parent / "site"
NEED = 537
ONE, FIRST, TOTAL = 180, 500, 4000   # KB（下の方の写真はあとから読むので、合計はゆるめ）


def pages():
    out = [S / "index.html"] + sorted(S.glob("*/index.html")) + sorted((S / "video").glob("*.html")) + [S / "manga" / "new-releases.html"]
    return sorted({p for p in out if p.exists() and not p.relative_to(S).as_posix().startswith("bot/")})


def chosen(tag):
    ss = re.search(r"""srcset=(?:'([^']+)'|"([^"]+)")""", tag)
    if ss:
        c = [(x.split()[0], int(x.split()[1][:-1])) for x in (ss.group(1) or ss.group(2)).split(",") if x.split()[-1].endswith("w")]
        if c:
            ok = [x for x in c if x[1] >= NEED]
            return (min(ok, key=lambda x: x[1]) if ok else max(c, key=lambda x: x[1]))[0]
    m = re.search(r"""\ssrc=(?:'([^']*)'|"([^"]*)"|([^ >]+))""", tag)
    return next((g for g in m.groups() if g), None) if m else None


def main():
    bad = []
    for p in pages():
        sizes = []
        for tag in re.findall(r"<img\b[^>]*>", p.read_text(encoding="utf-8", errors="replace")):
            u = chosen(tag)
            if not u:
                continue
            if u.startswith("https://totalyamanote.jp/"):
                u = "/" + u[len("https://totalyamanote.jp/"):]
            if u.startswith(("http", "data:", "//")):
                continue
            u = urllib.parse.unquote(u.split("?")[0])
            f = Path(os.path.normpath(str(S / u.lstrip("/")) if u.startswith("/") else str(p.parent / u)))
            if f.exists() and "brand" not in f.parts:
                sizes.append((f.stat().st_size // 1024, f.name))
        name = p.relative_to(S).as_posix()
        big = [x for x in sizes if x[0] > ONE]
        if big:
            bad.append(f"重い：{name} 1枚が大きい {len(big)}枚（例 {max(big)[1]} {max(big)[0]}KB）")
        if sum(s for s, _ in sizes[:4]) > FIRST:
            bad.append(f"重い：{name} 最初の4枚 {sum(s for s, _ in sizes[:4])}KB")
        if sum(s for s, _ in sizes) > TOTAL:
            bad.append(f"重い：{name} 合計 {sum(s for s, _ in sizes)}KB")
    print("\n".join(bad) if bad else f"重さの点検：{len(pages())}ページ 問題なし")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

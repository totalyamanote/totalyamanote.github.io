"""全ページの日付表示を、その日（日本時間）の日付にそろえる（2026-12-14、Shogoの指示「全部 毎日 その日の日付に更新して」）。

書き換えるのは日付の印だけで、本文・リンク・価格などはさわらない。
- 本文の「更新日：YYYY-MM-DD」
- タイトル・説明文などの【M/D更新】（【毎朝更新】のような文字はそのまま）
- 構造化データの "dateModified": "YYYY-MM-DD"
- sitemap.xml の <lastmod>
使い方：python bot/today_dates.py [サイトのフォルダ]（既定はカレントフォルダ）。何度動いても同じ結果になる。
"""
import datetime
import re
import sys
from pathlib import Path

JST = datetime.timezone(datetime.timedelta(hours=9))


def main():
    site = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    d = datetime.datetime.now(JST).date()
    iso, md = d.isoformat(), f"{d.month}/{d.day}"
    subs = [
        (re.compile(r"更新日：\d{4}-\d{2}-\d{2}"), f"更新日：{iso}"),
        (re.compile(r"【\d{1,2}/\d{1,2}更新】"), f"【{md}更新】"),
        (re.compile(r'("dateModified": ?")\d{4}-\d{2}-\d{2}'), rf"\g<1>{iso}"),
    ]
    changed = 0
    for f in sorted(site.rglob("*.html")):
        rel = f.relative_to(site).as_posix()
        if rel.startswith((".git/", "bot/", "node_modules/")):
            continue
        with open(f, encoding="utf-8", newline="") as fh:
            t = fh.read()
        n = t
        for pat, rep in subs:
            n = pat.sub(rep, n)
        if n != t:
            with open(f, "w", encoding="utf-8", newline="") as fh:
                fh.write(n)
            changed += 1
    sm = site / "sitemap.xml"
    if sm.exists():
        with open(sm, encoding="utf-8", newline="") as fh:
            t = fh.read()
        n = re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{iso}</lastmod>", t)
        if n != t:
            with open(sm, "w", encoding="utf-8", newline="") as fh:
                fh.write(n)
            changed += 1
    print(f"{iso}: {changed} ファイルの日付をそろえました")


if __name__ == "__main__":
    main()

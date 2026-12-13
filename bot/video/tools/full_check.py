"""ページを作った・大きく変えたあとの総点検（2026-11-27 持ち主「ページできたことにすべてオールチェック」）。
Google向けの設定・SEO・サイトの作り・リンク切れ・回遊（ページどうしのつながり）をまとめて調べる。公開（反映）したあとに実行する。

使い方：python3 tools/full_check.py            ← 全部
       python3 tools/full_check.py --quick    ← 購入ボタンの行き先の確認（数分かかる）を省く
終了コード：問題があれば1。このほかに手で行うこと（出力の最後にも表示）：
  1) 新しいページをスマホ幅（375）で開き、右にはみ出さない・画像が出る・メニューがつぶれないことを目で確かめる
  2) Search Console の「インデックス登録をリクエスト」（割り当て超過が出るまで。data/gsc_requested.json に記録）
"""
import datetime
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SITE = HERE / "site"


def run(name, args, cwd=HERE):
    p = subprocess.run([sys.executable] + args, cwd=cwd, capture_output=True, text=True, timeout=1500)
    out = (p.stdout + p.stderr).strip()
    print(f"\n=== {name}\n{out[-3000:]}")
    return p.returncode, out


def new_pages(days=2):
    since = (datetime.date.today() - datetime.timedelta(days=days - 1)).isoformat()
    p = subprocess.run(["git", "-C", str(SITE), "log", f"--since={since} 00:00", "--diff-filter=A", "--name-only", "--pretty=format:"],
                       capture_output=True, text=True)
    return sorted({x for x in p.stdout.split() if x.endswith(".html") and (SITE / x).exists()})


def main():
    bad = []
    code, _ = run("名札・計測・サイトマップ・検索", [str(HERE / "tools" / "publish_audit.py")])
    if code:
        bad.append("名札・計測・サイトマップ")
    code, out = run("Googleの作法（全ページ）", [str(HERE / "seo_audit.py")], cwd=SITE)
    if code or "問題あり 0" not in out:
        bad.append("Googleの作法")
    code, out = run("回遊（トップからたどる）", [str(HERE / "tools" / "crawl_check.py")])
    if code or "開けない 0／" not in out or "たどれない 0／" not in out:
        bad.append("回遊・開けないページ")
    if "--quick" not in sys.argv:
        code, _ = run("購入ボタンの行き先", [str(HERE / "tools" / "link_check.py")])
        if code:
            bad.append("購入ボタンの行き先（一時的な通信エラーは、時間をおいてもう一度）")
    pages = new_pages()
    gsc = json.loads((HERE / "data" / "gsc_requested.json").read_text(encoding="utf-8"))
    done = {u for v in gsc.get("requested", {}).values() for u in v} | set(gsc.get("already_indexed", []))
    wait = [p for p in pages if "https://totalyamanote.jp/" + p not in done]
    print(f"\n=== きのうと今日の新しいページ {len(pages)}本（Googleへの登録依頼がまだ {len(wait)}本）")
    for p in wait:
        print("   https://totalyamanote.jp/" + p)
    print("\n結果：" + ("問題なし" if not bad else "要対応＝" + "、".join(bad)))
    print("手で行うこと：新しいページをスマホ幅で目で確かめる／Search Consoleの登録依頼（割り当て超過が出るまで）")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

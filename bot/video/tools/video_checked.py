"""U-NEXTの作品ページで配信状況を確かめた結果を取り込み、確かめた日を今日にする（2026-11-28 持ち主「日付も最新に・毎日変更しといて」）。
使い方：
  python3 tools/video_checked.py list            → 掲載中の全作品の番号（SID）を出力。ブラウザで https://video.unext.jp/title/<SID> を1つずつ開いて確かめる
  python3 tools/video_checked.py apply 結果.json  → 結果は {"SID…": {"status": "見放題"|"ポイント"|"終了", "episodes": 数 or 0}, …}
記録と違う作品が1本でもあれば、何も書き換えずに一覧を出して終わる（終了コード2）。直してからもう一度。
全作品を確かめられなかったときも書き換えない（確かめていない作品に今日の日付を付けない）。"""
import datetime, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
D = HERE / "data"
FILES = [D / "unext_dramas.json", D / "unext_movies.json", D / "unext_anime_tv.json", D / "unext_titles.json"]
# U-NEXTの「全◯話」に本編でない特別映像が含まれる作品（引く本数）。日本三國は全13話のうち1本が制作の裏話で、本編は第1〜12話（2026-12-01確認）
EXTRA = {"SID0282460": 1}


def rows():
    """掲載中の作品ページ → (SID, 題名, 記録している状況, 記録の話数)"""
    pages = {f.stem for f in (HERE / "site" / "video" / "w").glob("*.html")}
    slug = eval(re.search(r"^SLUG = (\{.*?\})$", (HERE / "gen_video.py").read_text(encoding="utf-8"), re.M)[1])
    out = {}
    for f, pre in zip(FILES[:3], ("d-", "m-", "a-")):
        for x in json.loads(f.read_text(encoding="utf-8")):
            m = re.search(r"SID(\d+)", x.get("title_url", "") or "")
            if m and pre + m[1] in pages:
                out[m[0]] = (x["title"], x["status"], str(x.get("seasons", "")))
    for t in json.loads(FILES[3].read_text(encoding="utf-8"))["titles"]:
        if slug.get(t["title"]) in pages:
            out[re.search(r"SID\d+", t["title_url"])[0]] = (t["title"], t["status"], str(t.get("seasons", "")))
    return out


def main():
    R = rows()
    if sys.argv[1] == "list":
        print(json.dumps(sorted(R), separators=(",", ":")))
        return 0
    res = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    missing = [s for s in R if s not in res]
    bad, grown = [], {}
    for s, (title, status, seasons) in R.items():
        r = res.get(s)
        if not r:
            continue
        want = "ポイント" if status.startswith("ポイント") else "見放題"
        if r.get("status") != want:
            bad.append((title, s, f"記録は{want}・U-NEXTは{r.get('status')}"))
        if r.get("episodes"):
            r = dict(r, episodes=int(r["episodes"]) - EXTRA.get(s, 0))
        m = re.match(r"全(\d+)話", seasons)
        if m and r.get("episodes") and int(m[1]) != int(r["episodes"]):
            # 放送中の作品で話数が増えただけなら、記録を新しい話数にする（毎週増えるので、日付の更新を止めない）
            if int(r["episodes"]) > int(m[1]) and re.search(r"更新中|放送中|毎週", seasons):
                grown[s] = (int(m[1]), int(r["episodes"]))
                continue
            bad.append((title, s, f"記録は全{m[1]}話・U-NEXTは全{r['episodes']}話"))
    if missing or bad:
        print("確かめていない", [(R[s][0], s) for s in missing][:20], len(missing))
        print("記録と違う", bad)
        return 2
    today = datetime.date.today().isoformat()
    for f in FILES:
        d = json.loads(f.read_text(encoding="utf-8"))
        for x in (d["titles"] if isinstance(d, dict) else d):
            m = re.search(r"SID\d+", x.get("title_url", "") or "")
            if m and m[0] in R:
                x["checked_at"] = today
                if m[0] in grown:
                    old, new = grown[m[0]]
                    x["seasons"] = x["seasons"].replace(f"全{old}話", f"全{new}話").replace(f"#{old}", f"#{new}")
        if isinstance(d, dict):
            d["checked_at"] = today
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    # 一覧に手書きしている「◯日時点で全◯話」の日付も、話数が合っていれば今日にする
    g = HERE / "gen_video.py"
    t = g.read_text(encoding="utf-8")
    h = res.get("SID0316421", {}).get("episodes")
    now = datetime.date.today()
    if h:
        t = re.sub(r"（\d{4}年\d{1,2}月\d{1,2}日時点で全\d+話）", f"（{now.year}年{now.month}月{now.day}日時点で全{h}話）", t)
        g.write_text(t, encoding="utf-8")
    if grown:
        print("話数を増やした", [(R[s][0], f"全{a}話→全{b}話") for s, (a, b) in grown.items()])
    print(f"確認した日を {today} にした：{len(R)}作品")
    return 0


if __name__ == "__main__":
    sys.exit(main())

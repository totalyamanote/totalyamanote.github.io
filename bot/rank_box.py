"""比較記事に「今日の楽天ランキング（上位5）」の段を入れ、更新のたびに入れ替える。
（2026-11-29 坂田さん「サイト流入増やし」。検索で「楽天 加湿器 ランキング」などで表示されているため、その日の順位を載せる）
使い方: python bot/rank_box.py   （環境変数 SITE_DIR・CONFIG_BASE は bf_article.py と同じ。bf_article.py からも毎朝呼ぶ）"""
import html, os, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from rakuten import Rakuten, load_config  # noqa: E402
from run_daily import short_name          # noqa: E402

SITE = Path(os.environ.get("SITE_DIR") or BASE.parent).resolve()
esc = html.escape
N = 5
# 記事名：(楽天のジャンルID, 見出しの言葉, 外す商品)
PAGES = {
    "humidifier": (204549, "加湿器", r"交換用|用フィルター|フィルターカートリッジ|アロマオイル|洗浄剤|クエン酸|温湿度計|精製水|詰め?替え?用"),
    "osechi": (410890, "おせち", r"重箱|お重のみ|祝箸"),
    "kani": (110411, "カニ", r"かにみそ缶|カニカマ|かまぼこ"),
    "shinmai": (201184, "お米", r"米びつ|米袋"),
    "protein": (567617, "プロテイン", r"シェイカー|プロテインバー|クッキー"),
    "hair-oil": (568579, "ヘアオイル", r"空容器|詰め替えボトル"),
}
CSS = ("<style>.rkb{list-style:none;padding:0;margin:10px 0;display:grid;gap:8px}"
       ".rkb a{display:grid;grid-template-columns:34px 76px 1fr;gap:10px;align-items:center;text-decoration:none;color:inherit;"
       "border:1px solid var(--line,#e6dfd5);border-radius:12px;padding:8px 10px;background:var(--card,#fff)}"
       ".rkb b.no{font-size:17px;text-align:center}.rkb img{width:76px;height:76px;object-fit:contain;background:#fff;border-radius:8px}"
       ".rkb span{min-width:0;font-size:13px;line-height:1.5}.rkb strong{display:block;font-size:14px}.rkb em{font-style:normal;color:#bf0000;font-weight:bold;font-size:15px}</style>")


def clean(name):
    s = re.sub(r"≪[^≫]*≫|《[^》]*》|「[^」]*(?:OFF|円|倍|位|まで)[^」]*」|「\s*」", " ", name)
    s = short_name(s, 400)
    s = " ".join(w for w in s.split() if not re.search(r"円|以上確定|値上げ|タダ|お得|1位|受賞", w))
    s = re.sub(r"^[!！?？、。・/／|｜:：)）\]\s]+", "", s)
    s = s or short_name(name, 400)
    return s if len(s) <= 42 else s[:41] + "…"


def box(items, word, now):
    day = f"{now.month}/{now.day}"
    rows = ""
    for it in items:
        nm = clean(it["name"])
        img = re.sub(r"_ex=\d+x\d+", "_ex=300x300", it["image"])   # 76ドットで表示するので軽い画像
        rv = f"レビュー{it['review_count']:,}件 ★{it['review_avg']}" if it["review_count"] else "レビューはまだありません"
        rows += (f"<li><a class=rk href='{esc(it['url'])}' rel='sponsored nofollow noopener' target=_blank><b class=no>{it['rank']}位</b>"
                 f"<img class=rkimg src='{esc(img)}' alt='{esc(nm)}' width=76 height=76 loading=lazy>"
                 f"<span><strong>{esc(nm)}</strong><em>¥{it['price']:,}</em>　{rv}</span></a></li>")
    return (f"<!--rank-->{CSS}<h2 id=rank>今日の楽天 {word}ランキング（{day}時点）</h2>"
            f"<p class=note>楽天市場の{word}ジャンルのランキング上位{len(items)}件を、順位のまま載せています（毎朝更新。付属品や別の種類の商品は除くため、順位が飛ぶことがあります）。"
            "価格・順位・レビューは取得した時点のものです。タップすると楽天市場の商品ページが開きます。</p>"
            f"<ol class=rkb>{rows}</ol><!--/rank-->")


def apply(api, now=None):
    now = now or datetime.now(timezone(timedelta(hours=9)))
    done = []
    for slug, (genre, word, ng) in PAGES.items():
        p = SITE / "articles" / f"{slug}.html"
        if not p.exists():
            continue
        try:
            items = [x for x in sorted(api.ranking(genre), key=lambda x: x["rank"])
                     if x.get("image") and not re.search(ng, x["name"])][:N]
        except Exception as e:
            print("ランキング失敗", slug, str(e)[:60]); continue
        if len(items) < N:
            continue
        t = p.read_text(encoding="utf-8")
        new = box(items, word, now)
        if "<!--rank-->" in t:
            t2 = re.sub(r"<!--rank-->.*?<!--/rank-->", lambda _: new, t, count=1, flags=re.S)
        else:   # はじめて入れる場所は「よくある質問」の前
            m = re.search(r"<h2[^>]*>よくある質問</h2>", t)
            if not m:
                print("入れる場所がありません", slug); continue
            t2 = t[:m.start()] + new + t[m.start():]
        if t2 != t:
            p.write_text(t2, encoding="utf-8")
        done.append(slug)
    print(f"楽天ランキングの段を更新：{len(done)}本 {done}")
    return done


if __name__ == "__main__":
    cfg = load_config(Path(os.environ.get("CONFIG_BASE") or BASE))
    if not cfg:
        sys.exit("設定が読めません")
    apply(Rakuten(cfg))

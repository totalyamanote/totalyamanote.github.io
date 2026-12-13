"""GitHub Actions 用の入口（game）。bot/manga/manga_cloud.py と同じやり方で、作業用の一時フォルダを組み立てて動かす。
  python bot/game/cloud.py                     … いつもの処理を最後まで（git の commit / push はしない。ワークフロー側で行う）
  python bot/game/cloud.py run <プログラム> …  … 1本だけ動かす（例: run tools/video_checked.py list）
鍵は環境変数 RAKUTEN_APP_ID・RAKUTEN_ACCESS_KEY・RAKUTEN_AFFILIATE_ID・YAHOO_APP_ID から読む。
組み立てた config.json は一時フォルダにだけ置き、リポジトリには書かない。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KIND = "game"
SRC = Path(__file__).resolve().parent
REPO = Path(os.environ.get("GITHUB_WORKSPACE") or SRC.parents[1]).resolve()
ROOT = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / f"{KIND}_root"
SHARED = REPO / "bot" / "manga" / "data"


def setup():
    missing = [k for k in ("RAKUTEN_APP_ID", "RAKUTEN_ACCESS_KEY", "RAKUTEN_AFFILIATE_ID", "YAHOO_APP_ID") if not os.environ.get(k)]
    if missing:
        sys.exit("環境変数がありません: " + " ".join(missing))
    if ROOT.exists():
        shutil.rmtree(ROOT)
    (ROOT / "data").mkdir(parents=True)
    (ROOT / "tools").mkdir()
    for f in SHARED.glob("*"):                       # マンガ側が毎日更新している新しいデータを先に
        if f.is_file():
            shutil.copy(f, ROOT / "data" / f.name)
    if (SRC / "data").exists():
        shutil.copytree(SRC / "data", ROOT / "data", dirs_exist_ok=True)
    for f in SRC.glob("*.py"):
        if f.name != "cloud.py":
            shutil.copy(f, ROOT / f.name)
    for f in (SRC / "tools").glob("*.py"):
        shutil.copy(f, ROOT / "tools" / f.name)
    public = REPO / "bot" / "config.public.json"
    shutil.copy(public, ROOT / "config.public.json")
    cfg = json.loads(public.read_text(encoding="utf-8"))
    cfg["application_id"] = os.environ["RAKUTEN_APP_ID"]
    cfg["access_key"] = os.environ["RAKUTEN_ACCESS_KEY"]
    cfg["affiliate_id"] = os.environ["RAKUTEN_AFFILIATE_ID"]
    cfg.setdefault("yahoo", {})["app_id"] = os.environ["YAHOO_APP_ID"]
    (ROOT / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    (ROOT / "site").symlink_to(REPO, target_is_directory=True)


def save_data():
    """このフォルダが持つデータ（と新しくできたもの）を持ち帰る。bot/manga/data は書き換えない。"""
    for f in (ROOT / "data").rglob("*"):
        rel = f.relative_to(ROOT / "data")
        if f.is_file() and ((SRC / "data" / rel).exists() or not (SHARED / rel).exists()):
            (SRC / "data" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, SRC / "data" / rel)


def run(*args, cwd=None, check=True):
    env = dict(os.environ, TZ=os.environ.get("TZ", "Asia/Tokyo"), PYTHONPATH=os.pathsep.join(filter(None, [str(ROOT), os.environ.get("PYTHONPATH")])))
    r = subprocess.run([sys.executable, *args], cwd=cwd or ROOT, env=env, capture_output=True, text=True, timeout=1800)
    out = (r.stdout + r.stderr).strip()
    print(out[-1500:], flush=True)
    if check and r.returncode:
        save_data()
        sys.exit(f"失敗: {' '.join(args)}")
    return out


def finish():
    """作り直したあとの仕上げと点検（手元の tools/publish_section.py と同じ順番。公開はしない）。"""
    run("tools/og_cards.py")
    run("-c", "import gen_hub, importlib.util as u; gen_hub.apply_basics(); "
              "s = u.spec_from_file_location('ga', 'site/bot/ga.py'); g = u.module_from_spec(s); s.loader.exec_module(g); g.apply('site')")
    run("gen_search.py")
    run("gen_seo.py")
    run("tools/weight_check.py", check=False)
    if "問題あり 0" not in run(str(ROOT / "seo_audit.py"), cwd=REPO):
        save_data()
        sys.exit("点検で問題があるので公開しない")
    save_data()


def main():
    run("tools/game_refresh.py")      # 価格が取れたソフトが少ないときは、ここで止まる
    run("tools/game_prices.py")
    run("tools/review_sum.py")
    run("gen_game.py")
    finish()
    print("公開するもの: game img/og search-index.json llms.txt sitemap.xml bot/game/data")


if __name__ == "__main__":
    setup()
    if len(sys.argv) > 2 and sys.argv[1] == "run":
        run(*sys.argv[2:])
        save_data()
    else:
        main()

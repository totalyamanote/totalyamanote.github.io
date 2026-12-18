"""図・キャラを全部入れ直す（何度回しても同じ）。2026-12-16
更新の最後（コミットの直前）に必ず回す。途中の作業が記事を書き換えて図が消えても、ここで戻る。
失敗しても更新全体は止めない。"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    for name in ("visual_box", "mascot_blocks", "mascot_blurb"):
        try:
            mod = __import__(name)
            r = mod.apply() if name == "visual_box" else mod.apply_all()
            print(name, r)
        except Exception as e:
            print(name, "失敗", str(e)[:100])
    try:   # 全ページ：最初の画面付近に買うボタン（2026-12-18。bot/topbtn.py・bot/data/topbtn.json。何度回しても同じ）
        import topbtn
        topbtn.main()
    except SystemExit:
        pass
    except Exception as e:
        print("topbtn 失敗", str(e)[:100])
    try:   # 違い型の案内役キャラ（吹き出し・図・まとめ）
        import mascot
        specs = json.loads(mascot.SPECS.read_text(encoding="utf-8")) if mascot.SPECS.exists() else {}
        print("mascot", {s: mascot.apply(s) for s in specs if not s.startswith("_")})
    except Exception as e:
        print("mascot 失敗", str(e)[:100])
    try:   # 重複した文の削除（最後にかける。bot/data/dedupe.json。何度回しても同じ）
        import dedupe
        print("dedupe", dedupe.apply_all())
    except Exception as e:
        print("dedupe 失敗", str(e)[:100])
    try:   # 長い説明を端的に（言い回しの置き換え。bot/data/concise.json。何度回しても同じ）
        import concise
        print("concise", concise.apply_all())
    except Exception as e:
        print("concise 失敗", str(e)[:100])


if __name__ == "__main__":
    main()

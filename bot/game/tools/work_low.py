# -*- coding: utf-8 -*-
"""検索の少ない作品（data/work_low_search.json）をトップ・上位の枠に載せないための判定（2026-12-07 持ち主）。"""
import json
from pathlib import Path
_P = Path(__file__).resolve().parent.parent / "data" / "work_low_search.json"
try:
    _D = json.loads(_P.read_text(encoding="utf-8"))
    _NAMES = [n for k in ("マンガ", "ゲーム", "動画") for n in _D.get(k, [])]
except Exception:  # noqa: BLE001
    _NAMES = []


def is_low(title):
    t = title or ""
    return any(n in t for n in _NAMES)

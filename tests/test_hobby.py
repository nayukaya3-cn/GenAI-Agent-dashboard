"""❶「好き」から就職へ（hobby_core.py）の部品と、学校長への提案ダッシュボード（principal_app.py）のテスト"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import hobby_core as hc

ROOT = Path(__file__).resolve().parents[1]
FLAT = {t: 3 for t in hc.TRAITS}


def test_self_check():
    hc._self_check()


@pytest.mark.parametrize("field", hc.FIELDS)
def test_every_field_is_complete(field):
    d = hc.FIELD_DETAIL[field]
    assert d["憧れ"] and d["一言"] and d["注意"] and d["ai_less"] and d["ai_more"]
    assert [p[0] for p in d["plan"]] == ["高1", "高2", "高3"]
    assert d["狙う順"].split(" → ")[0] == d["jobs"][0][0]   # いちばん狙いやすい職種が先頭


def test_liked_field_rises():
    base = [r["職種"] for r in hc.match_jobs([], FLAT, top=15)]
    liked = [r["職種"] for r in hc.match_jobs(["アニメ・映像"], FLAT, top=15)]
    assert liked.index("動画編集") < base.index("動画編集")


def test_weak_trait_lowers_score():
    hi = {r["職種"]: r["点"] for r in hc.match_jobs([], {**FLAT, "論理・数字": 5}, top=15)}
    lo = {r["職種"]: r["点"] for r in hc.match_jobs([], {**FLAT, "論理・数字": 1}, top=15)}
    assert hi["製造業のCAD"] > lo["製造業のCAD"]


def test_talk_uses_at_most_two_fields():
    talk = hc.principal_talk(["ゲーム", "3DCG・模型", "ネット・配信"])
    assert "テスター・QA" in talk and "製造業のCAD" in talk and "ECサイト運営" not in talk


def test_principal_app_runs(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "principal_app.py"), default_timeout=30).run()
    assert not at.exception, at.exception

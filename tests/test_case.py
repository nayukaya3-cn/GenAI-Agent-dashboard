"""⑧ 研究事例（非公開）のテスト。本物の本文は使わず、case_core.SAMPLE（架空）で確かめる"""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import case_core as cc

ROOT = Path(__file__).resolve().parents[1]


def test_self_check():
    cc._self_check()


def _app(monkeypatch, secrets: dict | None) -> AppTest:
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "views" / "hobby.py"), default_timeout=30)
    if secrets is not None:
        at.secrets["case_study"] = secrets
    return at.run()


def _texts(at: AppTest) -> str:
    return " ".join(str(e.value) for kind in ("markdown", "info", "error", "subheader", "caption") for e in getattr(at, kind))


def test_locked_without_secrets(monkeypatch):
    at = _app(monkeypatch, None)
    assert not at.exception
    assert "非公開" in _texts(at) and cc.SAMPLE["title"] not in _texts(at)


def test_wrong_passcode_keeps_it_closed(monkeypatch):
    at = _app(monkeypatch, {"passcode": "right", "data": json.dumps(cc.SAMPLE, ensure_ascii=False)})
    at.text_input(key="case_code").input("wrong")
    at.button[[b.label for b in at.button].index("開く")].click()
    at.run()
    assert not at.exception
    assert cc.SAMPLE["title"] not in _texts(at) and "合言葉が違います" in _texts(at)


def test_right_passcode_opens(monkeypatch):
    at = _app(monkeypatch, {"passcode": "right", "data": json.dumps(cc.SAMPLE, ensure_ascii=False)})
    at.text_input(key="case_code").input("right")
    at.button[[b.label for b in at.button].index("開く")].click()
    at.run()
    assert not at.exception, at.exception
    assert cc.SAMPLE["title"] in _texts(at)


def test_several_cases_share_one_passcode(monkeypatch):
    """続編（case_study_2）は合言葉を共通で使い、開いたあとに切りかえられる"""
    plain = {**cc.SAMPLE, "series": "（見本）続編", "title": "（見本）続編の事例", "measures": [], "marks": [], "worksheets": [],
             "timeline": [{"時期": "4月", "出来事": "見本"}], "partners": [{"枠組み": "見本", "中身": "見本", "支えたもの": "見本"}],
             "equipment": [{"もの": "見本", "入手": "見本", "メモ": "見本"}], "labels": {"連携校": "講師・連携先"}}
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "views" / "hobby.py"), default_timeout=30)
    at.secrets["case_study"] = {"passcode": "right", "data": json.dumps(cc.SAMPLE, ensure_ascii=False)}
    at.secrets["case_study_2"] = {"data": json.dumps(plain, ensure_ascii=False)}
    at.run()
    assert plain["title"] not in _texts(at)          # 開く前は見えない
    at.text_input(key="case_code").input("right")
    at.button[[b.label for b in at.button].index("開く")].click()
    at.run()
    at.radio(key="case_pick").set_value(1).run()
    assert not at.exception, at.exception
    assert plain["title"] in _texts(at) and "ここまでの経緯" in _texts(at)


def test_private_case_is_not_in_repo():
    """非公開の研究事例の本文が、リポジトリのファイルに混ざっていないこと。

    確かめる語句はリポジトリに書かない。手元のファイル（1行に1語）を環境変数 CASE_PRIVATE_WORDS で渡したときだけ実行する。
    """
    import os
    src = os.environ.get("CASE_PRIVATE_WORDS")
    if not src:
        pytest.skip("CASE_PRIVATE_WORDS が無いので省略")
    words = [w.strip() for w in Path(src).read_text(encoding="utf-8").splitlines() if w.strip()]
    found = []
    for path in ROOT.rglob("*"):
        if path.is_file() and ".git" not in path.parts and path.name != "secrets.toml" and path.suffix != ".pyc":
            text = path.read_text(encoding="utf-8", errors="ignore")
            found += [f"{path.relative_to(ROOT)}" for w in words if w in text]
    assert not found, f"非公開の事例の語句が入っているファイル：{sorted(set(found))}"

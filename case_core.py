"""非公開の研究事例（❶「好き」から就職へ ⑧）の読み込み・検証・合言葉の部品。

研究事例の本文はこのリポジトリ（公開）に入れない。Streamlit の Secrets に置く：

    [case_study]
    passcode = "自分だけが知る合言葉"
    data = \'\'\'{ ...1つ目の事例のJSON... }\'\'\'

    [case_study_2]          # 続編を足すときは、表を増やす（合言葉は [case_study] のものを共通で使う）
    data = \'\'\'{ ...2つ目の事例のJSON... }\'\'\'

Streamlit 非依存。`python case_core.py` で自己チェックできる。
SAMPLE は形を示すための架空の事例で、画面のテストにだけ使う。
"""
from __future__ import annotations

import hmac
import json

MAX_TRIES = 5

# 必須の項目（キー → 型）
SCHEMA: dict[str, type] = {
    "title": str,          # 事例名
    "subtitle": str,       # 一行の説明
    "byline": str,         # 作成日・作成者
    "aim": str,            # ねらい
    "sessions": list,      # 各回 {回, 日付, 連携校, 役割, 体験, 回答数, 結果, 成果}
    "findings": list,      # データからわかったこと {見出し, 本文}
    "measures": list,      # 前後の平均 {回, 指標, 時点: [..], 値: [..]}
    "marks": list,         # 人のマーク {回, 内容, 該当, 全体}
    "issues": list,        # 残る課題（文字列）
    "next": list,          # 今後に向けて {時期, 内容}
    "worksheets": list,    # 4コマ漫画ワークシート {シート, ねらい, 支援}
    "roadmap": list,       # ロードマップとの対応 {段階, この事例では, アニメ・マンガ・ゲームへの応用}
    "caution": str,        # 結果の扱い
}
# あってもなくてもよい項目（キー → 型）。前後の測定がない実践記録は measures・marks・worksheets を空にする
OPTIONAL: dict[str, type] = {
    "series": str,             # 何編か（例：「美容・メイク系」「続編：3Dプリンター造形師」）
    "timeline": list,          # 経緯 {時期, 出来事}
    "partners": list,          # 連携・協働の枠組み {枠組み, 中身, 支えたもの}
    "equipment": list,         # 機材・ソフト {もの, 入手, メモ}
    "labels": dict,            # 表示名の上書き（例：{"連携校": "講師・連携先", "回答数": "形式"}）
    "worksheets_title": str,   # 教材の見出し
}
SESSION_KEYS = ["回", "日付", "連携校", "役割", "体験", "回答数", "結果", "成果"]


def passcode_ok(given: str, expected: str) -> bool:
    """合言葉の照合。expected が空なら必ず False（設定し忘れで開かないように）"""
    return bool(expected) and hmac.compare_digest((given or "").encode(), expected.encode())


def case_tables(secrets: dict) -> list[str]:
    """Secrets の中で事例が入っている表の名前を、case_study, case_study_2, case_study_3 … の順に返す"""
    names = [k for k in secrets if k == "case_study" or (k.startswith("case_study_") and k[11:].isdigit())]
    return sorted(names, key=lambda k: 1 if k == "case_study" else int(k[11:]))


def load_cases(secrets: dict) -> list[dict]:
    """Secrets の全体から事例をすべて読む。読めない事例は {"error": 理由, "table": 表の名前} にして返す"""
    out = []
    for name in case_tables(secrets):
        raw = dict(secrets[name]).get("data")
        if not raw:
            continue
        try:
            out.append({**load_case(raw), "table": name})
        except ValueError as e:
            out.append({"error": str(e), "table": name})
    return out


def load_case(raw: str | dict) -> dict:
    """Secrets の data（JSON文字列）を読み、形を確かめて返す。形が違えば ValueError"""
    try:
        case = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"研究事例の data が JSON として読めません（{e.lineno}行目）") from e
    missing = [k for k in SCHEMA if k not in case]
    if missing:
        raise ValueError(f"研究事例に足りない項目があります：{missing}")
    wrong = [k for k, t in {**SCHEMA, **OPTIONAL}.items() if k in case and not isinstance(case[k], t)]
    if wrong:
        raise ValueError(f"研究事例の項目の型が違います：{wrong}")
    for s in case["sessions"]:
        if any(k not in s for k in SESSION_KEYS):
            raise ValueError(f"各回には {SESSION_KEYS} が必要です")
    for m in case["measures"]:
        if len(m.get("時点", [])) != len(m.get("値", [])) or len(m["値"]) < 2:
            raise ValueError(f"前後の平均は、時点と値を同じ数（2つ以上）にしてください：{m.get('指標')}")
    for m in case["marks"]:
        if not 0 <= int(m["該当"]) <= int(m["全体"]):
            raise ValueError(f"人のマークは 0 ≦ 該当 ≦ 全体 にしてください：{m.get('内容')}")
    return case


def person_marks(hit: int, total: int) -> str:
    """●（そうだった人）と○（そうではなかった人）の並び"""
    if not 0 <= hit <= total:
        raise ValueError("0 ≦ 該当 ≦ 全体 にしてください")
    return "●" * hit + "○" * (total - hit)


def secrets_template(case: dict, passcode: str = "自分だけが知る合言葉", table: str = "case_study") -> str:
    """Secrets に貼る TOML を組み立てる（data は JSON をそのまま三重引用符で包む）。
    合言葉は [case_study] にだけ書く。続編（case_study_2 など）は data だけ"""
    if table != "case_study" and not (table.startswith("case_study_") and table[11:].isdigit()):
        raise ValueError("表の名前は case_study か case_study_2, case_study_3 … にしてください")
    body = json.dumps(load_case(case), ensure_ascii=False, indent=1)
    if "'''" in body:
        raise ValueError("本文に ''' を含めないでください（TOML の区切りと重なります）")
    head = f'[{table}]\n' + (f'passcode = "{passcode}"\n' if table == "case_study" else "")
    return head + f"data = '''\n{body}\n'''\n"


# 形を示すための架空の事例（実在の学校・数字ではない）
SAMPLE = {
    "title": "（見本）探究専門コース × 専門学校リレー",
    "subtitle": "架空の見本です。本物の事例は Secrets に置きます。",
    "byline": "2026年 見本",
    "aim": "体験の前後で気持ちがどう変わるかを、生徒が自分のデータで確かめる。",
    "sessions": [
        {"回": "①", "日付": "4/1", "連携校": "見本A校", "役割": "動機づけ", "体験": "見本の実技", "回答数": "10",
         "結果": "見本の結果", "成果": "見本の成果"},
        {"回": "②", "日付": "5/1", "連携校": "見本B校", "役割": "データ収集", "体験": "見本の実技", "回答数": "10",
         "結果": "見本の結果", "成果": "見本の成果"},
    ],
    "findings": [{"見出し": "見本", "本文": "見本の本文"}],
    "measures": [{"回": "5/1", "指標": "見本の指標", "時点": ["前", "後"], "値": [2.0, 3.0]}],
    "marks": [{"回": "5/1", "内容": "見本の内容", "該当": 7, "全体": 10}],
    "issues": ["見本の課題"],
    "next": [{"時期": "次年度", "内容": "見本の内容"}],
    "worksheets": [{"シート": "シート1", "ねらい": "見本", "支援": "見本"}],
    "roadmap": [{"段階": "① 授業・実習", "この事例では": "見本", "アニメ・マンガ・ゲームへの応用": "見本"}],
    "caution": "見本です。",
}


def _self_check() -> None:
    assert load_case(SAMPLE)["title"].startswith("（見本）")
    assert load_case(json.dumps(SAMPLE, ensure_ascii=False))["sessions"][0]["回"] == "①"
    assert passcode_ok("abc", "abc") and not passcode_ok("abc", "") and not passcode_ok("", "abc")
    assert person_marks(2, 5) == "●●○○○"
    # 測定のない実践記録（measures・marks・worksheets が空）でも読める。任意項目も型を確かめる
    plain = {**SAMPLE, "measures": [], "marks": [], "worksheets": [], "timeline": [{"時期": "4月", "出来事": "見本"}],
             "labels": {"連携校": "講師・連携先"}}
    assert load_case(plain)["labels"]["連携校"] == "講師・連携先"
    # 複数の事例：case_study → case_study_2 → case_study_10 の順。読めない事例はエラーとして残す
    sec = {"case_study": {"passcode": "x", "data": json.dumps(SAMPLE, ensure_ascii=False)},
           "case_study_10": {"data": "{"}, "case_study_2": {"data": json.dumps(plain, ensure_ascii=False)},
           "case_studyX": {"data": "{"}, "instagram": {"passcode": "y"}}
    cases = load_cases(sec)
    assert [c["table"] for c in cases] == ["case_study", "case_study_2", "case_study_10"]
    assert "error" in cases[2] and "error" not in cases[1]
    toml = secrets_template(SAMPLE, "x")
    assert toml.startswith("[case_study]") and '"title"' in toml
    import tomllib
    parsed = tomllib.loads(toml)["case_study"]
    assert parsed["passcode"] == "x" and load_case(parsed["data"])["title"] == SAMPLE["title"]
    two = tomllib.loads(toml + secrets_template(SAMPLE, table="case_study_2"))
    assert "passcode" not in two["case_study_2"] and len(load_cases(two)) == 2
    for bad in ("{", json.dumps({"title": "x"}), json.dumps({**SAMPLE, "marks": [{"内容": "x", "該当": 5, "全体": 3}]}),
                json.dumps({**SAMPLE, "measures": [{"指標": "x", "時点": ["前"], "値": [1, 2]}]}),
                json.dumps({**SAMPLE, "labels": ["x"]})):
        try:
            load_case(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("ValueError が出るはず")


if __name__ == "__main__":
    _self_check()
    print("case_core: 自己チェック OK")

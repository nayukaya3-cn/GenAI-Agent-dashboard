"""❶「好き」から就職へ ⑧ 研究事例（非公開）の画面。

本文はリポジトリに入れず、Streamlit の Secrets（.streamlit/secrets.toml、または Community Cloud の Settings → Secrets）に置く：
    [case_study]
    passcode = "自分だけが知る合言葉"
    data     = '''{ ...JSON（形は case_core.SCHEMA）... }'''
    [case_study_2]                     # 続編（合言葉は共通）
    data     = '''{ ... }'''
合言葉を知っている本人だけが開ける。まちがいは MAX_TRIES 回まで。
"""
import altair as alt
import pandas as pd
import streamlit as st

import case_core as cc
import ui


def _secrets() -> dict:
    try:
        return {k: dict(v) for k, v in st.secrets.items() if k.startswith("case_study")}
    except Exception:  # noqa: BLE001  secrets.toml が無いとき
        return {}


def _gate(cfg: dict) -> bool:
    """合言葉の入力。開けたら True"""
    if st.session_state.get("case_open"):
        return True
    tries = st.session_state.get("case_tries", 0)
    if tries >= cc.MAX_TRIES:
        st.error("合言葉のまちがいが続いたため、この画面では開けません。ページを読み込みなおしてください。", icon="🔒")
        return False
    with st.form("case_gate", border=True):
        st.markdown("🔒 **非公開の研究事例**（作成者のみ閲覧できます）")
        code = st.text_input("合言葉", type="password", key="case_code")
        if st.form_submit_button("開く"):
            if cc.passcode_ok(code, str(cfg.get("passcode", ""))):
                st.session_state["case_open"] = True
                st.session_state["case_tries"] = 0
                st.rerun()
            st.session_state["case_tries"] = tries + 1
            st.error(f"合言葉が違います（あと {cc.MAX_TRIES - tries - 1} 回）")
    return False


def render() -> None:
    sec = _secrets()
    cfg = sec.get("case_study", {})
    if not (cfg.get("passcode") and cfg.get("data")):
        st.info("この研究事例は非公開です。作成者だけが、合言葉を入れて閲覧できます。", icon="🔒")
        with st.expander("作成者向け：設定のしかた"):
            st.write("本文と合言葉は GitHub に入れず、Streamlit の Secrets に置きます（.streamlit/secrets.toml は .gitignore 済み）。")
            st.code('[case_study]\npasscode = "自分だけが知る合言葉"\ndata = \'\'\'\n{ "title": "...", ... }\n\'\'\'\n\n'
                    '[case_study_2]   # 続編（合言葉は共通）\ndata = \'\'\'\n{ "title": "...", ... }\n\'\'\'', language="toml")
            st.caption("data の形は case_core.py の SCHEMA・OPTIONAL・SAMPLE を見てください。")
        return
    if not _gate(cfg):
        return
    cases = cc.load_cases(sec)
    for bad in (c for c in cases if "error" in c):
        st.error(f"研究事例（{bad['table']}）を読み込めません：{bad['error']}")
    cases = [c for c in cases if "error" not in c]
    if not cases:
        return
    pick = st.radio("研究事例", range(len(cases)), horizontal=True, key="case_pick",
                    format_func=lambda i: cases[i].get("series") or f"事例{i + 1}：{cases[i]['title'][:18]}…")
    _show(cases[pick])


def _show(case: dict) -> None:
    lab = {k: case.get("labels", {}).get(k, k) for k in cc.SESSION_KEYS}
    top_l, top_r = st.columns([5, 1], vertical_alignment="center")
    with top_l:
        st.caption(f"研究事例（非公開） ／ {case['byline']}")
        st.subheader(case["title"])
    with top_r:
        if st.button("🔒 閉じる", key="case_close", width="stretch"):
            st.session_state["case_open"] = False
            st.rerun()
    st.write(case["subtitle"])
    st.info(f"ねらい：{case['aim']}", icon="🎯")

    if case.get("timeline"):
        st.markdown("#### ここまでの経緯")
        st.markdown("\n".join(f"- **{t['時期']}**　{t['出来事']}" for t in case["timeline"]))

    if case.get("partners"):
        st.markdown("#### 連携・協働の枠組み")
        for col, p in zip(st.columns(len(case["partners"])), case["partners"]):
            with col, st.container(border=True):
                st.markdown(f"**{p['枠組み']}**")
                st.write(p["中身"])
                st.caption(f"支えたもの：{p['支えたもの']}")

    st.markdown("#### 実施の流れ")
    for col, s in zip(st.columns(len(case["sessions"])), case["sessions"]):
        with col, st.container(border=True):
            st.markdown(f"**{s['回']} {s['日付']}**")
            st.caption(s["役割"])
            st.write(s["連携校"])
            st.caption(f"{lab['体験']}：{s['体験']}（{lab['回答数']} {s['回答数']}）")
    with st.expander("各回の中身と成果（一覧表）"):
        st.dataframe(pd.DataFrame(case["sessions"], columns=cc.SESSION_KEYS).rename(columns=lab), hide_index=True, width="stretch")

    st.markdown("#### わかったこと")
    for f in case["findings"]:
        st.markdown(f"- **{f['見出し']}** {f['本文']}")
    if case["measures"]:
        st.markdown("#### 体験の前後の平均（5段階）")
        for col, m in zip(st.columns(min(len(case["measures"]), 4)) * 4, case["measures"]):
            df = pd.DataFrame({"時点": m["時点"], "平均": m["値"]})
            base = alt.Chart(df).encode(x=alt.X("時点:N", title=None, sort=None, axis=alt.Axis(labelAngle=0)),
                                        y=alt.Y("平均:Q", scale=alt.Scale(domain=[1, 5]), title=None))
            chart = (base.mark_line(color=ui.S1, strokeWidth=3, point=alt.OverlayMarkDef(color=ui.S1, size=70))
                     + base.mark_text(dy=-12, color=ui.S1, fontWeight="bold").encode(text=alt.Text("平均:Q", format=".2f")))
            with col, st.container(border=True):
                st.markdown(f"**{m['回']}　{m['指標']}**")
                st.altair_chart(chart.properties(height=190), width="stretch")
        st.caption("1〜5の平均。いちばん右の点が授業の後。")

    if case["marks"]:
        st.markdown("#### 人のマークで見る（●そうだった人　○そうではなかった人）")
        st.dataframe(pd.DataFrame([{"回": m["回"], "内容": m["内容"], "人数": f"{m['全体']}人中{m['該当']}人",
                                    "人のマーク": cc.person_marks(int(m["該当"]), int(m["全体"]))} for m in case["marks"]]),
                     hide_index=True, width="stretch")

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**残る課題**")
        st.markdown("\n".join(f"- {x}" for x in case["issues"]))
    with c2, st.container(border=True):
        st.markdown("**今後に向けて（案）**")
        st.markdown("\n".join(f"- **{n['時期']}**：{n['内容']}" for n in case["next"]))

    if case["worksheets"]:
        st.markdown(f"#### {case.get('worksheets_title', '絵（4コマ漫画）で考える探究ワークシート')}")
    for w in case["worksheets"]:
        st.markdown(f"- **{w['シート']}**：{w['ねらい']}  \n  <small>支援：{w['支援']}</small>", unsafe_allow_html=True)

    if case.get("equipment"):
        st.markdown("#### 機材・ソフト")
        st.dataframe(pd.DataFrame(case["equipment"], columns=["もの", "入手", "メモ"]), hide_index=True, width="stretch")

    st.markdown("#### ロードマップとの対応：アニメ・マンガ・ゲームへの応用")
    for r in case["roadmap"]:
        with st.container(border=True):
            c1, c2, c3 = st.columns([1, 3, 3])
            c1.markdown(f"**{r['段階']}**")
            c2.caption("この事例では")
            c2.write(r["この事例では"])
            c3.caption("アニメ・マンガ・ゲームへの応用")
            c3.write(r["アニメ・マンガ・ゲームへの応用"])
    st.warning(case["caution"], icon="⚠️")
    ui.link("entry", "❷ 働く入口をつくる：評価表の記録をベイズで見る（同じ考え方）")

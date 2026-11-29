"""❶「好き」から就職へ：アニメ・マンガ・ゲームが好きな生徒を、職業の専門性につなげて就職まで導く道（ロードマップ）。
学校長への提案ダッシュボード（principal_app.py）のコーナー。計算とデータは hobby_core.py（Streamlit 非依存）。
"""
import altair as alt
import pandas as pd
import streamlit as st

import case_ui
import entry_core as ec
import hobby_core as hc
import ui

st.caption("学校長への提案 ／ ❶ 対象：郊外の公立高校（普通科）")
st.title("「好き」から就職へ：アニメ・マンガ・ゲームのロードマップ")
st.write(hc.CORE)
st.info(hc.PITCH, icon="🏫")
st.divider()

tabs = st.tabs(["① なぜ今か", "② 全体像", "③ 分野別ロードマップ", "④ 生徒の「好き」から探す",
                "⑤ 検定の見込み（ベイズ）", "⑥ 学校長への提案", "⑦ 学校・家庭／注意点", "⑧ 研究事例 🔒"])

# ------------------------------------------------------------
with tabs[0]:
    st.subheader("広島県の高校入試で起きていること")
    for title, big, num, mean, url in hc.CONTEXT:
        with st.container(border=True):
            c1, c2 = st.columns([2, 3])
            c1.markdown(f"**{title}**")
            c1.markdown(f"### {big}")
            c2.write(num)
            c2.caption(f"意味：{mean}　[出典]({url})")
    st.subheader("他県の先例：郊外の公立校 × マンガ・アニメ")
    st.dataframe(pd.DataFrame([p[:3] for p in hc.PRECEDENTS], columns=["学校", "中身", "学べる点"]),
                 hide_index=True, width="stretch")
    st.caption("出典：" + "・".join(f"[{p[0].split('「')[0]}]({p[3]})" for p in hc.PRECEDENTS))
    st.success("結論：普通科で特色の弱い郊外校は「学級減 → 統合」に入りやすい。"
               "「好き」を就職につなぐコースは、中学生に選ばれる理由になり、県の「魅力化・特色化」の枠で提案できる。", icon="💡")

# ------------------------------------------------------------
with tabs[1]:
    st.subheader("5分野の全体像：憧れの職種の「となり」へずらす")
    st.dataframe(pd.DataFrame([{
        "好きなもの": f"{hc.FIELD_ICON[f]} {f}", "憧れの職種（狭き門）": hc.FIELD_DETAIL[f]["憧れ"],
        "近くにある、求人の多い職種（狙う順）": hc.FIELD_DETAIL[f]["狙う順"],
        "高卒での就職（いちばん狙いやすい職種）": hc.FIELD_DETAIL[f]["jobs"][0][4]} for f in hc.FIELDS]),
        hide_index=True, width="stretch")
    st.caption(hc.EASE_NOTE)

    st.subheader("3年間の共通の流れ")
    for col, (step, when, body, proof) in zip(st.columns(len(hc.CYCLE)), hc.CYCLE):
        with col, st.container(border=True):
            st.markdown(f"**{step}**")
            st.caption(when)
            st.write(body)
            st.caption(f"証明：{proof}")
    st.caption("検定や実習で見つかった課題は、①の授業に戻して練習し直します。"
               "制作職は高卒ですぐに就くのが難しいため、「専門学校で2年学んでから就職する」ルートも最初から計画に入れます。")

    st.subheader("学年 × 分野の検定マップ")
    grid = pd.DataFrame({f"{hc.FIELD_ICON[f]} {f}": [p[2] for p in hc.FIELD_DETAIL[f]["plan"]] for f in hc.FIELDS},
                        index=["高1", "高2", "高3"]).T
    st.dataframe(grid, width="stretch")

    st.subheader("高卒での就職しやすさ（一般的な傾向）")
    rk = pd.DataFrame([{"順位": i + 1, "分野 → 狙う職種": f"{f} → {job}", "理由": why}
                       for i, (f, job, why) in enumerate(hc.RANKING)])
    rk["高さ"] = len(rk) - rk["順位"] + 1
    chart = alt.Chart(rk).mark_bar(color=ui.S1, cornerRadiusEnd=4).encode(
        x=alt.X("高さ:Q", title="就職しやすさ（順位を高さにしたもの）", axis=alt.Axis(labels=False, ticks=False)),
        y=alt.Y("分野 → 狙う職種:N", sort=alt.SortField("順位"), title=None, axis=alt.Axis(labelLimit=320)),
        tooltip=["順位", "分野 → 狙う職種", "理由"])
    st.altair_chart(chart.properties(height=220), width="stretch")
    st.dataframe(rk[["順位", "分野 → 狙う職種", "理由"]], hide_index=True, width="stretch")
    st.caption("生徒の得意なことと、地域の実際の求人（ハローワークの高卒求人など）を併せて判断してください。")

# ------------------------------------------------------------
with tabs[2]:
    field = st.radio("分野", hc.FIELDS, horizontal=True, key="hobby_field", format_func=lambda f: f"{hc.FIELD_ICON[f]} {f}")
    d = hc.FIELD_DETAIL[field]
    st.markdown(f"**憧れ：{d['憧れ']}** → **狙う順：{d['狙う順']}**")
    st.subheader("近くにある3つの職種")
    st.dataframe(pd.DataFrame([{k: j[k] for k in ["職種", "仕事の中身", "「好き」が活きる点", "必要なスキル", "高卒での就職", "補足"]}
                               for j in hc.jobs(field)]), hide_index=True, width="stretch")
    st.subheader("3年間の進め方（例）")
    st.dataframe(pd.DataFrame(d["plan"], columns=["学年", "授業・実習", "検定（例）", "作品集"]), hide_index=True, width="stretch")
    st.subheader("生成AIの影響")
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**AIが手伝う（減る）仕事**")
        st.markdown("\n".join(f"- {x}" for x in d["ai_less"]))
    with c2, st.container(border=True):
        st.markdown("**人に残る・増える仕事**")
        st.markdown("\n".join(f"- {x}" for x in d["ai_more"]))
    st.caption("授業では「AIで案を出す → 人が選ぶ → 手で仕上げる」流れを最初から練習します。")
    st.success(f"指導の一言：{d['一言']}", icon="💬")
    st.warning(d["注意"], icon="⚠️")
    if field == "3DCG・模型":
        ui.link("entry", "❷ 働く入口をつくる：ものづくり（3Dモデリング・3Dプリンター）の具体例を見る")

# ------------------------------------------------------------
with tabs[3]:
    st.subheader("生徒の「好き」と「得意」から、となりの職種を探す")
    st.write("面談で生徒と一緒に動かす画面です。順位は話し合いのきっかけで、進路を決めつけるものではありません。")
    c1, c2 = st.columns([2, 3])
    with c1:
        likes = st.multiselect("好きなもの", hc.FIELDS, default=["イラスト・マンガ"], key="hobby_likes",
                               format_func=lambda f: f"{hc.FIELD_ICON[f]} {f}")
        route = st.radio("考えている進路", ["高卒で就職", "専門学校を経て就職"], horizontal=True, key="hobby_route")
    with c2:
        traits = {t: st.slider(t, 1, 5, 3, key=f"hobby_trait_{t}", help="1：苦手　3：ふつう　5：得意") for t in hc.TRAITS}
    top = hc.match_jobs(likes, traits, route=route, top=5)
    df = pd.DataFrame([{"順": i + 1, "職種": f"{r['分野']} → {r['職種']}", "点": r["点"], "好き": r["好き"],
                        "得意": r["得意"], "進路の道": r["道"], "高卒での就職": r["高卒での就職"],
                        "活きる得意": "・".join(r["活きる得意"]) or "—"} for i, r in enumerate(top)])
    long = df.melt(id_vars=["順", "職種"], value_vars=["好き", "得意", "進路の道"], var_name="内訳", value_name="点の内訳")
    chart = alt.Chart(long).mark_bar().encode(
        x=alt.X("sum(点の内訳):Q", title="相性の点（内訳）"), y=alt.Y("職種:N", sort=alt.SortField("順"), title=None, axis=alt.Axis(labelLimit=320)),
        color=alt.Color("内訳:N", scale=alt.Scale(domain=["好き", "得意", "進路の道"], range=[ui.S1, ui.S2, "#9aa3ad"]),
                        legend=alt.Legend(orient="bottom")),
        tooltip=["職種", "内訳", "点の内訳"])
    st.altair_chart(chart.properties(height=230), width="stretch")
    st.dataframe(df, hide_index=True, width="stretch")
    first = top[0]
    st.success(f"まず話してみる職種：**{first['分野']} → {first['職種']}**（{first['仕事の中身']}）。"
               f"必要なスキル：{first['必要なスキル']}。", icon="🧭")
    st.caption("点 = 好きな分野なら +3 ＋ 特性の重み×（得意の度合い−3）÷2 ＋ 進路の道（高卒就職なら就職のしやすさ 0〜3、専門学校経由なら一律1.5）。"
               "重みはすべて仮置きです。hobby_core.py の FIELD_DETAIL を書きかえて使います。生徒の氏名や成績は入力しません。")

# ------------------------------------------------------------
with tabs[4]:
    st.subheader("検定に届くかを、模擬問題の記録からベイズで見る")
    st.write("過去問や模擬問題で「合格ラインに届いた回数」から、本番で届く確率を推定します（ベータ分布）。回数が少ないうちは幅が広く出ます。")
    exams = sorted({p[2] for f in hc.FIELDS for p in hc.FIELD_DETAIL[f]["plan"] if p[2] != "—"})
    c1, c2 = st.columns(2)
    with c1:
        st.selectbox("検定（例）", exams, key="hobby_exam")
        att = st.number_input("模擬問題を解いた回数", 0, 100, 6, key="hobby_att")
        suc = st.number_input("合格ラインに届いた回数", 0, 100, 4, key="hobby_suc")
    if suc > att:
        st.warning("届いた回数は、解いた回数以下にしてください。")
    else:
        r = ec.step_probability(int(suc), int(att))
        with c2, st.container(border=True):
            st.metric("届く確率（平均）", f"{r['平均']:.0%}")
            st.write(f"80%の確からしさで {r['下']:.0%}〜{r['上']:.0%} の間")
            st.write(f"「8割を超える」確率：{r['8割を超える確率']:.0%}")
        if r["平均"] < 0.6:
            st.info("まだ届かない回が多い段階です。間違えた分野を授業（①）に戻して練習し直してから受験日を決めます。", icon="🔁")
        else:
            st.info("受験の目安に近づいています。実際の受験日から逆算して、残りの回数を決めます。", icon="📅")
        st.caption("目安であって合否ではありません。計算は ❷ の「評価をベイズで見る」と同じ部品（entry_core.step_probability）です。")

# ------------------------------------------------------------
with tabs[5]:
    st.subheader("学校長への段階提案：講座 → 本物の依頼 → コース化")
    st.dataframe(pd.DataFrame(hc.PHASES, columns=["時期", "やること", "学校の負担", "判断の材料"]), hide_index=True, width="stretch")
    st.subheader("成果指標（KPI）")
    st.dataframe(pd.DataFrame(hc.KPI, columns=["指標", "測るもの", "比べ方"]), hide_index=True, width="stretch")
    st.caption("志願者数は少子化や入試制度の変化の影響を受けます。コースの効果は、近い条件の学校との「差の差」で見ると、まぎれこむ要因を減らせます。")
    st.subheader("既存のPC室と無料ソフトで始める")
    st.dataframe(pd.DataFrame(hc.FREE_TOOLS, columns=["分野", "ソフト"]), hide_index=True, width="stretch")
    st.caption("ライセンスの条件は、導入前に各ソフトの公式ページで確かめてください。")

    st.subheader("学校長へのトーク")
    pick = st.multiselect("話の中心にする分野（2つまで）", hc.FIELDS, default=["3DCG・模型", "イラスト・マンガ"],
                          max_selections=2, key="hobby_talk_fields")
    long_t = st.toggle("2分版（背景・具体例・ひとことを足す）", key="hobby_talk_long")
    try:
        st.text_area("トーク（そのまま読める形）", hc.principal_talk(pick, long=long_t), height=300 if long_t else 140,
                     key=f"hobby_talk_{'_'.join(pick)}_{long_t}")
    except ValueError as e:
        st.warning(str(e))
    st.divider()
    st.markdown("**特別支援学校／通信制・サポート校向けの提案はこちら**")
    ui.link("entry", "❷ 働く入口をつくる：校長への提案（作業学習×生成AI）を開く")

# ------------------------------------------------------------
with tabs[6]:
    st.write("5分野とも、AIが「作る」部分を手伝う分、**「聞く・選ぶ・確かめる・期限までに納める」力**が評価されるようになります。")
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**学校でできること**")
        st.markdown("\n".join(f"- {x}" for x in hc.SCHOOL_DO))
    with c2, st.container(border=True):
        st.markdown("**ご家庭でできること**")
        st.markdown("\n".join(f"- {x}" for x in hc.HOME_DO))
    st.subheader("注意点")
    st.dataframe(pd.DataFrame(hc.CAUTIONS, columns=["項目", "注意すること"]), hide_index=True, width="stretch")

# ------------------------------------------------------------
with tabs[7]:
    case_ui.render()   # 本文は Secrets にあり、合言葉を知っている作成者だけが開ける

ui.contact()

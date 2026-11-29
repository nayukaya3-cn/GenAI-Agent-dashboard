"""
学校長への提案ダッシュボード（Streamlit）
起動： streamlit run principal_app.py
コーナー❶ 「好き」から就職へ（views/hobby.py、計算は hobby_core.py）
コーナー❷ 働く入口をつくる：校長への提案（views/entry.py、計算は entry_core.py。メインの app.py と同じページを共有）
"""
import streamlit as st

import social as sn

st.set_page_config(page_title="学校長への提案 × 生成AI", page_icon="🏫", layout="wide")
pages = {
    "学校長への提案": [
        st.Page("views/hobby.py", title="❶「好き」から就職へ｜アニメ・マンガ・ゲーム", url_path="roadmap", default=True),
        st.Page("views/entry.py", title="❷ 働く入口をつくる｜特別支援学校／通信制・サポート校", url_path="entry"),
    ],
}
nav = st.navigation(pages)
with st.sidebar:
    st.caption("この提案の考え方")
    st.markdown("<small>生徒の「好き」や作業学習を、検定・実習で外から確かめ、就職までつなぐ。"
                "生成AIは主役ではなく、教員の時間を生み出す道具。</small>", unsafe_allow_html=True)
    st.divider()
    st.caption("つくった人の活動")
    sn.buttons("で活動内容を見る", stacked=True)
    st.divider()
    st.caption("この画面は生成AIを呼び出さず、入力を外へ送りません。初期表示の人・数字・点数は仮置きです。"
               "入試の数字は広島県などの公表値（2026年11月時点）です。")
    st.caption("農＋X ダッシュボード本体は app.py（同じリポジトリ）。")
nav.run()

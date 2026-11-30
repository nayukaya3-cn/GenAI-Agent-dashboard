"""⑥ 支援先の声を読む ─「6 語の特徴」タブの画面部分（テキスト分析 第5〜7回）

計算は diary_text.py（Streamlit 非依存）。Colab 版の手順は notebooks/06_diary_voice_textanalysis_colab.ipynb。
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

import diary_text as dt
import ui

SEQ = ["#e6effa", "#104281"]


def _pct(x) -> str:
    return "—" if x is None else f"{x:.0%}"


def tab(d: dict, labels: dict, basis: str, key: str) -> None:
    rows, p = d["rows"], d["preset"]
    groups, unit, gcol, target = p["groups"], p["unit"], p["group_col"], p["target"]
    st.write(f"数えた語の**となり**と、{gcol}ごとに**よく使われる言葉**を見ます。区切りは文字2-gram（2文字ずつずらす）で、"
             "句読点と置きかえた語（作業者A・取引先A・［電話番号］）はまたぎません。形態素解析で区切る版は Colab のノートで比べられます。")

    st.markdown("**① となりの文字（第6回）**：キーワードのすぐ後ろ・前に何が続くか。否定（「はなかった」「ではな」）がここで見えます。")
    c1, c2, c3 = st.columns([2, 1, 1])
    word = c1.selectbox("キーワード", [g[1] for g in groups], key=f"{key}_nb_w")
    side = c2.radio("どちら側", ["after", "before"], format_func=lambda s: "すぐ後ろ" if s == "after" else "すぐ前", horizontal=True, key=f"{key}_nb_s")
    width = c3.slider("文字数", 1, 4, 3, key=f"{key}_nb_n")
    st.dataframe(pd.DataFrame(dt.neighbors(rows, word, side, width)), hide_index=True, width="stretch", height=220)
    st.caption(f"件数＝その並びがある{unit}の数、回数＝出てきた回数。並びの多さは、困りごとの多さではありません。")

    st.markdown(f"**② {gcol}ごとの特徴語（第7回 BoW・TF-IDF）**")
    st.caption(f"{gcol}ごとに{unit}を1つの文書に束ね、TF＝回数、IDF＝ln((1+N)/(1+DF))+1（平滑化・正規化なし）。"
               f"N＝{gcol}の数。どの{gcol}にも出る言葉は重みが下がります。根拠の（回数・その語が出る{gcol}の数・重み）まで読みます。")
    tt = pd.DataFrame(dt.top_terms(rows, k=5)).rename(columns={"作業": gcol, "日誌数": f"{unit}数"})
    st.dataframe(tt, hide_index=True, width="stretch", height=38 * (len(tt) + 1) + 4)
    sim = pd.DataFrame(dt.similar_tasks(rows))
    if not sim.empty:
        st.caption("言葉が近い組（コサイン類似度）："
                   + "、".join(f"{a}×{b} {v:.2f}" for a, b, v in sim.head(3)[["作業1", "作業2", "近さ"]].itertuples(index=False))
                   + f"。同じ道具・同じ困りごとが書かれる{gcol}の目安です。")

    st.markdown(f"**③ 困りごとの連鎖**（基準：{dt_basis(basis)}{unit}）")
    a, b = st.columns(2)
    with a:
        st.caption(f"同じ{unit}に一緒に書かれた組")
        st.dataframe(pd.DataFrame(dt.cooccur(rows, groups, basis, labels)), hide_index=True, width="stretch")
    with b:
        same = st.toggle(f"同じ{gcol}の次の{unit}だけ", True, key=f"{key}_ch_same")
        ch = pd.DataFrame(dt.chains(rows, groups, basis, labels, same))
        if ch.empty:
            st.caption("続いた組はありません。")
        else:
            st.altair_chart(alt.Chart(ch).mark_rect(stroke="white", strokeWidth=2).encode(
                x=alt.X("次:N", sort=[g[1] for g in groups], title=f"次の{unit}", axis=alt.Axis(orient="top", labelAngle=0)),
                y=alt.Y("前:N", sort=[g[1] for g in groups], title=None),
                color=alt.Color("回数:Q", scale=alt.Scale(range=SEQ), legend=None), tooltip=["前", "次", "回数", "例"])
                + alt.Chart(ch).mark_text(fontSize=13).encode(x=alt.X("次:N", sort=[g[1] for g in groups]),
                                                              y=alt.Y("前:N", sort=[g[1] for g in groups]), text="回数:Q"),
                width="stretch")
    st.caption("日付の前後で並んでいても、前が次を起こしたとはいえません（原因は原文と現場で確かめる）。")

    st.markdown(f"**④ 判定モデル（ナイーブベイズ）**：③で人が付けた判定を教師に、キーワードの前6文字・後ろ10文字の文字2-gramから「{target}か」を推定します。")
    loo = dt.nb_loo(rows, groups, labels)
    if loo["n"] < 6 or len({x["人"] for x in loo["行"]}) < 2:
        st.info("人の判定が少ないか、「該当」「該当せず」の片方しかありません。③で判定を増やすと試せます。")
    else:
        m1, m2, m3 = st.columns(3)
        m1.metric("モデル（1件ずつ抜いて予測）", f"{loo['モデル正解']}/{loo['n']}", help="Leave-One-Out：その1件を学習に使わずに当てた数")
        m2.metric("否定の印のルール", f"{loo['ルール正解']}/{loo['n']}")
        m3.metric("多い方を答えるだけ", f"{loo['多い方を答えるだけ']}/{loo['n']}", help="比べる基準。これを超えないモデルは使わない")
        st.caption("ルールの例外はこの判定例を見て作ったので、同じデータで高く出るのは当然です。モデルは1件ずつ抜いて確かめていますが、"
                   "件数が少ないうちは「多い方を答えるだけ」との差が偶然の範囲かもしれません。新しい文で確かめるまで採用しません。")
        f = pd.DataFrame(dt.nb_top_features(rows, groups, labels, k=6))
        if not f.empty:
            f["向き"] = ["該当へ" if v > 0 else "該当せずへ" for v in f["対数オッズ"]]
            st.dataframe(f[["特徴", "向き", "該当で", "該当せずで", "対数オッズ"]].round(2), hide_index=True, width="stretch")
            st.caption("■ はキーワードの位置。「■は」「はな」のように否定へ傾く並びが、ルールの辞書と同じものを拾えているかを見ます。")

    keys = [g[0] for g in groups]
    if {"d", "h"} <= set(keys):
        st.markdown("**⑤ 遅れの原因の候補と、時期で分けた比較（因果の注意）**")
        ct = pd.DataFrame(dt.cause_tags(rows, "d", basis, labels))
        if not ct.empty:
            st.dataframe(ct, hide_index=True, width="stretch", height=220)
            st.caption("候補：" + "、".join(f"{c}={pat.replace('|', '・')}" for c, pat in dt.CAUSES.items())
                       + "。印は語の一致で、原因を決めるのは原文を読んだ人です（遅れの原因を分けて記録する、がエージェントに任せる仕事の前提）。")
        months = st.multiselect("繁忙期とみなす月", list(range(1, 13)), default=[7, 8, 9], key=f"{key}_busy")
        sf = pd.DataFrame(dt.stratified(rows, "h", "d", basis, labels, dt.busy_season(months or [7, 8, 9])))
        show = pd.DataFrame({"層": sf["層"], "人手あり": [f"{_pct(r)}（{k}/{n}）" for r, k, n in zip(sf["あり_割合"], sf["あり_うち該当"], sf["あり_件"])],
                             "人手なし": [f"{_pct(r)}（{k}/{n}）" for r, k, n in zip(sf["なし_割合"], sf["なし_うち該当"], sf["なし_件"])],
                             "差": [("—" if v is None else f"{v:+.0%}") for v in sf["差"]]})
        st.markdown("「人手」が書かれた日誌と書かれていない日誌で、「遅れ」が書かれた割合")
        st.dataframe(show, hide_index=True, width="stretch")
        st.caption("全体の差と、時期で分けた差を比べます。向きや大きさが変わるなら、時期（繁忙期・天候）が両方に効いている可能性があります。"
                   "件数がとても少ないので、差は仮説を立てる材料にとどめ、因果効果とは書きません。")
    ui.link("measure", "仮説を小さく試して比べる（道具箱 07 確かめる）", "📊")


def dt_basis(basis: str) -> str:
    return {"all": "一致した", "noneg": "否定の可能性を除いた", "human": "人が判定した"}.get(basis, "")

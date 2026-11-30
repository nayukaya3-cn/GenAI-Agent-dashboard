"""
作業日誌・お客さんの声の「困りごと分析」 ─ 語の特徴（テキスト分析 第5〜7回）の計算部品

diary_core.py で匿名化・照合・人の判定をしたあとの行（rows）を受け取り、
  ⑥-1 区切る（第5回）   ：句読点・置換済みの語（作業者A・取引先A・［電話番号］）をまたがない単位に分ける。
                          既定は文字2-gram。形態素解析器（fugashi＋unidic-lite）は任意。
  ⑥-2 となりを見る（第6回）：キーワードのすぐ前・すぐ後ろ。句読点をまたがない順序つきの組。
  ⑥-3 BoW・TF-IDF（第7回）：作業（便）ごとに文を束ねて回数表をつくり、平滑化IDFで重みを付ける。
  ⑥-4 連鎖               ：同じ日誌で一緒に書かれた困りごと、次の日誌へ続いた困りごと。
  ⑥-5 判定モデル（ベイズ） ：人の判定を教師にしたナイーブベイズを、1件ずつ抜いて確かめる（LOO）。
  ⑥-6 原因の候補と層別（因果の注意）：「遅れ」の原因らしき語に印を付け、時期で分けて比べる。
の順に扱う。

方針（diary_core.py と同じ）
  - 生成AIを呼び出さない。外へ何も送らない。分析に使うのは匿名化後の文（anon）だけ。
  - 件数・重み・確率は「書かれ方」の要約で、困りごとの重さ・人数・因果ではない。
  - 原因の辞書・繁忙期の月は仮置きの目安。最後に決めるのは原文を読んだ人。

Streamlit に依存しない。`python diary_text.py` で自己チェック。
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Sequence
from math import exp, log

# ============================================================
# ⑥-1 区切る（第5回）
# ============================================================
BOUNDARY = "␞"   # 境界の目印（本文には出ない文字）
_PROTECT = re.compile(r"(作業者|会員|取引先)[A-Z]{1,2}|［[^］]*］")
_PUNCT = re.compile(r"[\s、。，．,.!！?？（）()「」『』［］\[\]・:：;；/／〜~\-ー]{1,}")
_CONTENT = re.compile(r"[一-龥々ァ-ヶA-Za-z0-9]")


def segments(text: str) -> list[str]:
    """句読点と置換済みの語で切った断片。断片をまたいだ組は作らない（第6回の境界の約束）"""
    t = _PROTECT.sub(BOUNDARY, text or "")
    t = _PUNCT.sub(BOUNDARY, t)
    return [s for s in t.split(BOUNDARY) if s]


def char_ngrams(text: str, n: int = 2, content_only: bool = False) -> list[str]:
    """断片ごとの文字n-gram（順序つき）。content_only なら漢字・カタカナ・英数字を1字以上ふくむ組だけ"""
    out = []
    for s in segments(text):
        out += [s[i:i + n] for i in range(len(s) - n + 1)]
    return [g for g in out if _CONTENT.search(g)] if content_only else out


def make_tagger():
    """fugashi＋unidic-lite があれば解析器を返す。無ければ None（手作業例を解析器の出力に見せかけない）"""
    try:
        import unidic_lite  # type: ignore
        from fugashi import Tagger  # type: ignore
        return Tagger(f'-r "{unidic_lite.DICDIR}/mecabrc" -d "{unidic_lite.DICDIR}"')
    except Exception:  # noqa: BLE001  未導入・設定エラーはどれも「解析器なし」
        return None


def word_tokens(text: str, tagger=None, content_only: bool = True) -> list[list[str]]:
    """断片ごとの語の列。tagger が None なら文字2-gram で代用する（どちらで区切ったかは記録に書く）"""
    out = []
    for s in segments(text):
        if tagger is None:
            toks = [s[i:i + 2] for i in range(max(0, len(s) - 1))] or [s]
            toks = [g for g in toks if _CONTENT.search(g)] if content_only else toks
        else:
            toks = []
            for w in tagger(s):
                pos = getattr(w.feature, "pos1", "") or ""
                if content_only and pos in ("助詞", "助動詞", "補助記号", "記号", "空白"):
                    continue
                toks.append(w.surface)
        if toks:
            out.append(toks)
    return out


def flat(segs: Sequence[Sequence[str]]) -> list[str]:
    return [t for s in segs for t in s]


# ============================================================
# ⑥-2 となりを見る（第6回）
# ============================================================
def ngrams(segs: Sequence[Sequence[str]], n: int = 2) -> list[tuple[str, ...]]:
    """断片ごとの順序つきn語の組。断片（句読点）をまたがない"""
    return [tuple(s[i:i + n]) for s in segs for i in range(len(s) - n + 1)]


def neighbors(rows: Sequence[dict], word: str, side: str = "after", width: int = 3) -> list[dict]:
    """キーワードのすぐ後ろ（前）の width 文字。句読点・置換済みの語で止める。
    返り値は「となり」ごとの 件数（日誌の数）・回数・ID。否定（なかった・ない）はここで見える"""
    occ: dict[str, dict] = {}
    for r in rows:
        for s in segments(r["anon"]):
            i = s.find(word)
            while i != -1:
                nb = s[i + len(word):i + len(word) + width] if side == "after" else s[max(0, i - width):i]
                nb = nb or "（句読点）"
                e = occ.setdefault(nb, {"となり": nb, "回数": 0, "ids": []})
                e["回数"] += 1
                if r["id"] not in e["ids"]:
                    e["ids"].append(r["id"])
                i = s.find(word, i + len(word))
    out = [{"となり": e["となり"], "件数": len(e["ids"]), "回数": e["回数"], "ID": ", ".join(e["ids"])} for e in occ.values()]
    return sorted(out, key=lambda x: (-x["件数"], -x["回数"], x["となり"]))


# ============================================================
# ⑥-3 BoW・TF-IDF（第7回）
# ============================================================
def bow(docs: dict[str, Sequence[str]]) -> tuple[list[str], dict[str, Counter]]:
    """文書ごとの回数表（Bag of Words）。語彙は最初に出た順"""
    counts = {d: Counter(t) for d, t in docs.items()}
    vocab = list(dict.fromkeys(t for toks in docs.values() for t in toks))
    return vocab, counts


def tfidf(counts: dict[str, Counter], vocab: Sequence[str] | None = None, normalize: bool = False) -> dict[str, dict[str, float]]:
    """TF＝文書内の生の回数、IDF＝ln((1+N)/(1+DF))+1（平滑化）。第7回と同じ式。normalize=True で文書ごとにL2正規化"""
    vocab = list(vocab) if vocab is not None else list(dict.fromkeys(w for c in counts.values() for w in c))
    n = len(counts)
    df = {w: sum(c[w] > 0 for c in counts.values()) for w in vocab}
    idf = {w: log((1 + n) / (1 + df[w])) + 1 for w in vocab}
    out = {}
    for d, c in counts.items():
        v = {w: c[w] * idf[w] for w in vocab if c[w]}
        if normalize:
            z = sum(x * x for x in v.values()) ** 0.5 or 1.0
            v = {w: x / z for w, x in v.items()}
        out[d] = v
    return out


def group_docs(rows: Sequence[dict], tokenizer: Callable[[str], list[str]], by: str = "task") -> dict[str, list[str]]:
    """作業（便）ごとに、その日誌の語を1つの文書に束ねる"""
    docs: dict[str, list[str]] = {}
    for r in rows:
        docs.setdefault(r[by], []).extend(tokenizer(r["anon"]))
    return docs


def top_terms(rows: Sequence[dict], tokenizer: Callable[[str], list[str]] | None = None, by: str = "task", k: int = 5,
              min_df_docs: int = 1) -> list[dict]:
    """作業ごとの TF-IDF 上位の語。根拠として回数・その語を含む作業の数（DF）を並べる"""
    tokenizer = tokenizer or (lambda t: char_ngrams(t, 2, content_only=True))
    docs = group_docs(rows, tokenizer, by)
    vocab, counts = bow(docs)
    w = tfidf(counts, vocab)
    df = {v: sum(c[v] > 0 for c in counts.values()) for v in vocab}
    n_rows = Counter(r[by] for r in rows)
    out = []
    for d in docs:
        ranked = sorted(w[d].items(), key=lambda x: (-x[1], -counts[d][x[0]], x[0]))
        ranked = [(t, s) for t, s in ranked if df[t] >= min_df_docs][:k]
        out.append({"作業": d, "日誌数": n_rows[d], "上位の語": "・".join(t for t, _ in ranked),
                    "根拠": "、".join(f"{t}（{counts[d][t]}回・{df[t]}作業・{s:.2f}）" for t, s in ranked)})
    return sorted(out, key=lambda x: -x["日誌数"])


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    num = sum(v * b.get(k, 0.0) for k, v in a.items())
    den = (sum(v * v for v in a.values()) ** 0.5) * (sum(v * v for v in b.values()) ** 0.5)
    return num / den if den else 0.0


def similar_tasks(rows: Sequence[dict], tokenizer: Callable[[str], list[str]] | None = None, by: str = "task") -> list[dict]:
    """作業どうしの言葉の近さ（TF-IDFのコサイン類似度）。同じ道具・同じ困りごとが書かれる作業を探す目安"""
    tokenizer = tokenizer or (lambda t: char_ngrams(t, 2, content_only=True))
    vocab, counts = bow(group_docs(rows, tokenizer, by))
    w = tfidf(counts, vocab)
    ds = list(w)
    out = [{"作業1": a, "作業2": b, "近さ": cosine(w[a], w[b])} for i, a in enumerate(ds) for b in ds[i + 1:]]
    return sorted(out, key=lambda x: -x["近さ"])


# ============================================================
# ⑥-4 連鎖：一緒に書かれた困りごと・次の日誌に続いた困りごと
# ============================================================
def _counted(r: dict, k: str, basis: str, labels: dict) -> bool:
    x = r["m"][k]
    if not x["hit"]:
        return False
    if basis == "noneg":
        return not x["neg"]
    if basis == "human":
        return labels.get((r["id"], k)) == 1
    return True


def cooccur(rows: Sequence[dict], groups: Sequence[tuple], basis: str, labels: dict) -> list[dict]:
    """同じ日誌に2つの困りごとが書かれた件数。分母はどちらかが書かれた件数"""
    out = []
    for i, (k1, b1, _) in enumerate(groups):
        for k2, b2, _ in groups[i + 1:]:
            a = [_counted(r, k1, basis, labels) for r in rows]
            b = [_counted(r, k2, basis, labels) for r in rows]
            both = [r["id"] for r, x, y in zip(rows, a, b) if x and y]
            either = sum(x or y for x, y in zip(a, b))
            out.append({"組": f"{b1}×{b2}", "一緒に": len(both), "どちらか": either, "ID": ", ".join(both)})
    return out


def chains(rows: Sequence[dict], groups: Sequence[tuple], basis: str, labels: dict, same_task: bool = False) -> list[dict]:
    """日付順で、ある困りごとの日誌の「次の日誌」（same_task なら同じ作業の次）に書かれた困りごと。前後関係で、因果ではない"""
    rs = sorted(rows, key=lambda r: (r["date"], r["n"]))
    out: dict[tuple[str, str], list[str]] = {}
    for i, r in enumerate(rs):
        nxt = next((q for q in rs[i + 1:] if q["task"] == r["task"]), None) if same_task else (rs[i + 1] if i + 1 < len(rs) else None)
        if nxt is None:
            continue
        for k1, b1, _ in groups:
            if not _counted(r, k1, basis, labels):
                continue
            for k2, b2, _ in groups:
                if _counted(nxt, k2, basis, labels):
                    out.setdefault((b1, b2), []).append(f"{r['id']}→{nxt['id']}")
    return sorted([{"前": a, "次": b, "回数": len(v), "例": ", ".join(v[:4])} for (a, b), v in out.items()],
                  key=lambda x: -x["回数"])


# ============================================================
# ⑥-5 判定モデル：人の判定を教師にしたナイーブベイズ（1件ずつ抜いて確かめる）
# ============================================================
def doc_label(r: dict, groups: Sequence[tuple], labels: dict) -> int | None:
    """一致した語のどれかを人が「該当」とした日誌は1、全部「該当せず」なら0、未判定は None"""
    ls = [labels.get((r["id"], k)) for k, _, _ in groups if r["m"][k]["hit"]]
    ls = [v for v in ls if v is not None]
    if not ls:
        return None
    return 1 if 1 in ls else 0


def context_features(r: dict, groups: Sequence[tuple], before: int = 6, after: int = 10) -> list[str]:
    """一致した語の前6文字・後ろ10文字の文字2-gram（句読点はまたがない）。キーワードそのものは「■」に置きかえる"""
    feats = []
    t = r["anon"]
    for k, _, _ in groups:
        for o in r["m"][k]["occ"]:
            ctx = t[max(0, o["s"] - before):o["s"]] + "■" + t[o["e"]:o["e"] + after]
            feats += char_ngrams(ctx, 2)
    return feats


def _nb_train(docs: Sequence[tuple[list[str], int]], alpha: float = 1.0) -> dict:
    cnt = [Counter(), Counter()]
    nd = [0, 0]
    for f, y in docs:
        cnt[y].update(f)
        nd[y] += 1
    vocab = set(cnt[0]) | set(cnt[1])
    return {"cnt": cnt, "tot": [sum(c.values()) for c in cnt], "nd": nd, "V": vocab, "a": alpha}


def _nb_post(m: dict, feats: Sequence[str]) -> float:
    """P(困りごと | 特徴)。学習に出てこない特徴は使わない。事前は (件数+1)/(合計+2)"""
    lp = []
    n = sum(m["nd"])
    for y in (0, 1):
        s = log((m["nd"][y] + 1) / (n + 2))
        for f in feats:
            if f in m["V"]:
                s += log((m["cnt"][y][f] + m["a"]) / (m["tot"][y] + m["a"] * len(m["V"])))
        lp.append(s)
    mx = max(lp)
    return exp(lp[1] - mx) / (exp(lp[0] - mx) + exp(lp[1] - mx))


def nb_loo(rows: Sequence[dict], groups: Sequence[tuple], labels: dict, threshold: float = 0.5) -> dict:
    """判定済みの日誌を1件ずつ抜いて学習・予測（Leave-One-Out）。同じ日誌でのルール（否定の印）とも比べる"""
    data = [(r, context_features(r, groups), doc_label(r, groups, labels)) for r in rows]
    data = [(r, f, y) for r, f, y in data if y is not None]
    res = []
    for i, (r, f, y) in enumerate(data):
        m = _nb_train([(ff, yy) for j, (_, ff, yy) in enumerate(data) if j != i])
        p = _nb_post(m, f)
        rule = int(any(r["m"][k]["hit"] and not r["m"][k]["neg"] for k, _, _ in groups))
        res.append({"ID": r["id"], "人": y, "モデル": int(p >= threshold), "P(該当)": p, "ルール": rule, "原文": r["anon"]})
    n = len(res)
    ok_m = sum(x["人"] == x["モデル"] for x in res)
    ok_r = sum(x["人"] == x["ルール"] for x in res)
    base = max(sum(x["人"] for x in res), n - sum(x["人"] for x in res)) if n else 0
    conf = {(a, b): sum(x["人"] == a and x["モデル"] == b for x in res) for a in (0, 1) for b in (0, 1)}
    return {"n": n, "モデル正解": ok_m, "ルール正解": ok_r, "多い方を答えるだけ": base, "混同": conf, "行": res}


def nb_top_features(rows: Sequence[dict], groups: Sequence[tuple], labels: dict, k: int = 8, min_count: int = 2) -> list[dict]:
    """全件で学習したときに「該当」「該当せず」へ強く傾く特徴（対数オッズ）。min_count 回未満の特徴は出さない"""
    docs = [(context_features(r, groups), doc_label(r, groups, labels)) for r in rows]
    docs = [(f, y) for f, y in docs if y is not None]
    if not docs:
        return []
    m = _nb_train(docs)
    V = len(m["V"])
    out = []
    for f in m["V"]:
        c1, c0 = m["cnt"][1][f], m["cnt"][0][f]
        if c1 + c0 < min_count:
            continue
        lo = log((c1 + 1) / (m["tot"][1] + V)) - log((c0 + 1) / (m["tot"][0] + V))
        out.append({"特徴": f, "該当で": c1, "該当せずで": c0, "対数オッズ": lo})
    out.sort(key=lambda x: -x["対数オッズ"])
    return out[:k] + [x for x in out[::-1][:k] if x not in out[:k]]


# ============================================================
# ⑥-6 原因の候補と層別（因果の注意）
# ============================================================
CAUSES = {
    "天候": "雨|台風|風が|猛暑|暑さ|梅雨",
    "機械": "故障|詰ま|壊れ|直らな|ノズル|ホース|選別機|乾燥機|コンバイン|刈払機|田植機|冷蔵庫|散布機",
    "人手": "人手|手が回らな|応援|残業|二人で|手作業",
    "段取り": "箱詰め|ラベル|印刷ミス|重な|連絡",
}


def cause_tags(rows: Sequence[dict], key: str, basis: str, labels: dict, causes: dict[str, str] | None = None) -> list[dict]:
    """key（例：遅れ）に該当した日誌に、原因らしき語の印を付ける。印は候補で、原因を決めるのは人"""
    causes = causes or CAUSES
    pats = {c: re.compile(p) for c, p in causes.items()}
    out = []
    for r in rows:
        if not _counted(r, key, basis, labels):
            continue
        hit = [c for c, p in pats.items() if p.search(r["anon"])]
        out.append({"ID": r["id"], "日付": r["date"], "作業": r["task"], "原因の候補": "・".join(hit) or "（印なし）", "原文": r["anon"]})
    return out


def stratified(rows: Sequence[dict], cause: str, effect: str, basis: str, labels: dict,
               stratum: Callable[[dict], str]) -> list[dict]:
    """cause（例：人手）が書かれた日誌と書かれていない日誌で、effect（例：遅れ）が書かれた割合を、層ごとに比べる。
    全体と層とで差の向きや大きさが変わるなら、時期などの別の要因（交絡）を疑う手がかりになる"""
    def row(name: str, rs: Sequence[dict]) -> dict:
        a = [r for r in rs if _counted(r, cause, basis, labels)]
        b = [r for r in rs if not _counted(r, cause, basis, labels)]
        pa = sum(_counted(r, effect, basis, labels) for r in a)
        pb = sum(_counted(r, effect, basis, labels) for r in b)
        ra, rb = (pa / len(a) if a else None), (pb / len(b) if b else None)
        return {"層": name, "あり_件": len(a), "あり_うち該当": pa, "あり_割合": ra, "なし_件": len(b), "なし_うち該当": pb,
                "なし_割合": rb, "差": (ra - rb) if ra is not None and rb is not None else None}
    out = [row("全体", rows)]
    for s in dict.fromkeys(stratum(r) for r in rows):
        out.append(row(s, [r for r in rows if stratum(r) == s]))
    return out


def busy_season(months: Sequence[int] = (7, 8, 9)) -> Callable[[dict], str]:
    ms = set(months)
    label = f"{min(ms)}〜{max(ms)}月" if ms else "繁忙期"

    def f(r: dict) -> str:
        m = re.match(r"^\d{4}-(\d{2})", r.get("month", ""))
        return f"繁忙期（{label}）" if m and int(m.group(1)) in ms else "それ以外"
    return f


# ============================================================
# 自己チェック
# ============================================================
def _self_check() -> None:
    # 第6回の4件：境界をまたがない二語・回数と件数
    assert segments("AI、AIは便利。") == ["AI", "AIは便利"]
    assert ngrams([["AI"], ["AI", "は", "便利"]]) == [("AI", "は"), ("は", "便利")]
    assert ngrams([["AI"]]) == [] and ngrams([]) == []
    assert char_ngrams("取引先Aへの納品", 2) == ["への", "の納", "納品"]          # 置換済みの語をまたがない
    assert char_ngrams("作業はした。", 2, content_only=True) == ["作業", "業は"]
    # 第7回の4件：BoW と平滑化IDF
    toks = {"A": ["AI", "は", "便利"], "B": ["AI", "AI", "は", "便利"], "C": ["AI", "は", "便利", "で", "は", "ない"], "D": ["録画", "は", "便利"]}
    vocab, counts = bow(toks)
    assert [counts["C"][w] for w in vocab] == [1, 2, 1, 1, 1, 0]
    w = tfidf(counts, vocab)
    assert abs(w["D"]["録画"] - (log(5 / 2) + 1)) < 1e-12 and abs(w["B"]["AI"] - 2 * (log(5 / 4) + 1)) < 1e-12
    assert w["A"]["便利"] == w["C"]["便利"] == 1.0                              # 全件に出る語の重みは1
    assert abs(sum(x * x for x in tfidf(counts, vocab, normalize=True)["C"].values()) - 1) < 1e-12
    # となり：否定が「後ろ」に見える
    rows = [{"id": "D1", "anon": "故障はなかった。"}, {"id": "D2", "anon": "故障して遅れ、故障も。"}]
    nb = {x["となり"]: x for x in neighbors(rows, "故障", "after", 2)}
    assert nb["はな"]["ID"] == "D1" and nb["して"]["件数"] == 1 and nb["も"]["回数"] == 1
    # サンプルで：TF-IDF・連鎖・判定モデル・層別
    import diary_core as dc
    d = dc.load("作業日誌（支援先の困りごと）")
    rs, g, lab = d["rows"], d["preset"]["groups"], d["labels"]
    tt = {x["作業"]: x for x in top_terms(rs)}
    assert "選別" in tt["出荷調整"]["上位の語"] or "別機" in tt["出荷調整"]["上位の語"], tt["出荷調整"]
    assert not any(re.search(r"作業者|取引先", x["上位の語"]) for x in tt.values())
    co = {x["組"]: x for x in cooccur(rs, g, "human", lab)}
    assert co["遅れ×故障"]["一緒に"] >= 1 and co["遅れ×人手"]["一緒に"] >= 1
    loo = nb_loo(rs, g, lab)
    assert loo["n"] == sum(dc_doc is not None for dc_doc in (doc_label(r, g, lab) for r in rs)) > 20
    assert 0 <= loo["モデル正解"] <= loo["n"] and all(0 <= x["P(該当)"] <= 1 for x in loo["行"])
    ct = cause_tags(rs, "d", "human", lab)
    assert ct and all(x["原因の候補"] for x in ct)
    st = stratified(rs, "h", "d", "human", lab, busy_season())
    assert st[0]["層"] == "全体" and st[0]["あり_件"] + st[0]["なし_件"] == len(rs)
    assert sum(x["あり_件"] + x["なし_件"] for x in st[1:]) == len(rs)
    print("diary_text: 自己チェック OK")


if __name__ == "__main__":
    _self_check()

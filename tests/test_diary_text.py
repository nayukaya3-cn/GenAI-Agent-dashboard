"""「X 売る」⑥ 6 語の特徴（N-gram・BoW・TF-IDF・判定モデル）の部品"""
import diary_core as dc
import diary_text as dt


def test_self_check():
    dt._self_check()


def test_bigrams_do_not_cross_boundaries_or_codes():
    assert dt.char_ngrams("AI、AI", 2) == ["AI", "AI"]
    assert all("作業者" not in g and "取引" not in g for g in dt.char_ngrams("作業者Aさんと取引先Bへ連絡", 2))


def test_tfidf_uses_only_anonymized_text():
    for name, p in dc.PRESETS.items():
        d = dc.load(name)
        for x in dt.top_terms(d["rows"]):
            assert not any(n in x["上位の語"] for n in p["names"] + p["orgs"]), (name, x)


def test_loo_never_trains_on_the_held_out_row():
    d = dc.load("作業日誌（支援先の困りごと）")
    g, lab = d["preset"]["groups"], d["labels"]
    one = next(r for r in d["rows"] if dt.doc_label(r, g, lab) is not None)
    flipped = {k: (1 - v if k[0] == one["id"] else v) for k, v in lab.items()}
    a = {x["ID"]: x["P(該当)"] for x in dt.nb_loo(d["rows"], g, lab)["行"]}
    b = {x["ID"]: x["P(該当)"] for x in dt.nb_loo(d["rows"], g, flipped)["行"]}
    assert abs(a[one["id"]] - b[one["id"]]) < 1e-12   # 自分のラベルを変えても、自分の予測は変わらない


def test_stratified_partitions_rows():
    d = dc.load("作業日誌（支援先の困りごと）")
    st = dt.stratified(d["rows"], "h", "d", "all", {}, dt.busy_season([7, 8, 9]))
    assert sum(x["あり_件"] + x["なし_件"] for x in st[1:]) == len(d["rows"])

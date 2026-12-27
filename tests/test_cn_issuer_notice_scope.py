"""Preserve name corrections and ties on the latest available prior announcement date."""
from scripts.cn_issuer_notice_scope import candidates


def test_keep_all_latest_prior_files_and_all_changes():
    def item(k, day, text="\u5173\u4e8e\u8463\u4e8b\u4f1a\u7684\u516c\u544a", size=216):
        return ["000123", k, text, 0, size, "o", day, "dated"]

    data = {k: item(k, d) for k, d in zip("abcd", ["20141010", "20141020", "20141020", "20141031"])}
    data["e"] = item("e", "20141030", size=1200)
    data["f"] = item("f", "20141029", "\u5173\u4e8e\u66f4\u6b63\u516c\u53f8\u540d\u79f0\u7684\u516c\u544a")
    data["g"] = item("g", "20141029", "\u62df\u53d8\u66f4\u8bc1\u5238\u7b80\u79f0")
    notices, days, paths = candidates(data, [["000123", "20141031"], ["000124", "20141031"]])
    assert notices == ["f", "g"] and paths == ["b", "c", "f", "g"]
    assert days[0][-2:] == ["20141020", ["b", "c"]]
    assert days[1][-2:] == [None, []]

import pytest

from deepstock.data.store import DataQualityError

from scripts import report_sec_periodic_annual_navigation as n


def stream_of(*texts):
    stream, edges = "", [0]
    for text in texts:
        stream += text
        edges.append(len(stream))
    return stream, edges


@pytest.mark.parametrize("heading,item,shape", [
    (["Item1A.RiskFactors"], "1a", "isolated"),
    (["PARTI", "Item1A.", "Risk", "Factors"], "1a", "split"),
    (["Item1A.RiskFactorscontinuebelow"], "1a", "other"),
    (["PARTII.Item1A.RiskFactors"], "1a", "other"),
    (["1aRiskFactors"], "1a", "other"),
    (["Item1B", "UnresolvedStaffComments"], "1b", "split"),
    (["Item1C.CyberSecurity"], "1c", "isolated"),
    (["Item2.Properties"], "2", "isolated"),
    (["Item2.UnregisteredSales"], "2", "other"),
])
def test_printed_native_boundary(heading, item, shape):
    text, edges = stream_of(*heading, "Newtext")
    decision = n.printed(text, edges, 0, item)
    assert decision["layout"] == shape and (decision["stop"] is None) == (shape == "other")
    assert n.printed(text, edges, 1, item)["layout"] == "inline"


@pytest.mark.parametrize("prefix,tag", [("TableOfContents", "contents"), ("14TableOfContents", "other"),
                                        ("Company", "other"), ("", "exact"), ("144", "page")])
def test_target_offset_distinct_from_confirmation(prefix, tag):
    text, edges = stream_of("Index", prefix, "Item1A.RiskFactors", "Main")
    body = len("Index")+len(prefix)
    marks = {"a": [body], "dup": [body, body], "other": [body+1]}
    anchors = [(0, 4, "a", "Item1A"), (0, 4, "a", "19"), (0, 4, "dup", "RiskFactors"),
               (0, 4, "other", "RiskFactors"), (0, 4, "unknown", "RiskFactors")]
    r = n.landing(text, sorted(set(edges)), {"targets": [5]}, marks, anchors, body, "1a")
    assert r["direct"] == {"number": 1, "page": 1} and r["position"] == tag
    assert r["offset"] == -len(prefix) and r["layout"] == "isolated"


def test_partial_labels_never_rewrite_navigation():
    text, edges = stream_of("Item1A", "RiskFactors", "Content")
    result = n.landing(text, edges, {"targets": []}, {}, [], 0, "1a")
    assert result["position"] == "none" and result["layout"] == "split" and result["direct"] == {}


def test_pair_denominators_overlap():
    pairs = [dict(combined=False, mapped=False, printed=True, statuses=["start_only", "end_disagreement"]),
             dict(combined=True, mapped=True, printed=True, statuses=["both"]*2),
             dict(combined=False, mapped=False, printed=False, statuses=["unbounded"]*2)]
    result = n.counts(dict(records={}, pairs=pairs))
    assert result["printed"] == 2 and result["combined"] == result["mapped"] == 1
    assert result["status_pairs"] == {"start_only": 1, "end_disagreement": 1, "unbounded": 1}


def test_wrong_prior_record_is_rejected(tmp_path):
    (tmp_path/"old.json").write_text("{}", encoding="ascii")
    with pytest.raises(DataQualityError):
        n.previous(tmp_path, "old")

"""Only sorted unique hashes and the public accession reach the comparison host."""
import json

from scripts.us_h2_news_fields import count, pin, projection


def test_fingerprint_domains_omissions_and_local_multiplicity():
    text = "Illustrative corporate notification of an upcoming announcement"
    ids = ["local-id", "another-id"]
    raw = {pin(i): dict(id=i, title=text, description="Short" if i == "local-id" else None) for i in ids}
    rows = [dict(filing=["0000000001", f"0000000001-24-{n:06d}", "2024-01-02"],
                 articles=[dict(key=k, original=pin(v)) for k, v in raw.items()]) for n in (1, 2)]
    queries, mapping = projection(rows, raw)
    assert len(queries[0][1]) == len(queries[1][1]) == 1 and queries[0][1] != queries[1][1]
    for excluded in [text, *ids, *raw.keys(), "title", "description"]:
        assert excluded not in json.dumps(queries)
    totals = count({"records": queries}, mapping)
    assert totals["queries"] == 2 and totals["pairs"] == 4
    assert totals["by_field"]["description"] == {"short": 2, "empty": 2}

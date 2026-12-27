"""Synthetic 8-K examples. Wording is local to a section, one exhibit and one attached role."""
from scripts.report_us_h2_exhibit_language import compare, count, dates, displayed, paired, phrases

ACCEPT = "2024-01-18T00:05:00+00:00"
SECTION = "Jane Doe, Chief Financial Officer, resigned."


def test_require_same_role_and_whole_name():
    d = compare(SECTION, "<html><body>Jane Doe resigned as CFO.</body></html>", ACCEPT, True)
    assert d["office"] == ["cfo"] and d["same_person"] == ["cfo"]
    assert not compare(SECTION, "<p>John Doe resigned as CFO.</p>", ACCEPT, True)["same_person"]
    assert not compare(SECTION, "<p>Jane Doe resigned as CEO.</p>", ACCEPT, True)["same_person"]
    assert paired("Doe resigned as CFO.") == set()
    assert phrases("We appointed a CFO.")["appointment"]


def test_visible_reader_excludes_hidden_text_but_preserves_adjacent_words():
    html = ("<html><body><p>Active <span hidden>CEO</span> company.</p>"
            "<p style='display: none'>Board</p><template>CFO</template><script>resigned</script>"
            "<p>Jane <b>Doe</b> resigned as CFO.</p></body></html>")
    rendered = displayed(html)
    assert all(word not in rendered for word in ("CEO", "Board"))
    assert rendered.count("CFO") == 1 and phrases(rendered)["explicit"] == ["cfo"]


def test_no_join_across_attachments_or_filing():
    a = compare(SECTION, "<p>Our chief financial officer participated.</p>", ACCEPT, True)
    b = compare(SECTION, "<p>One director resigned.</p>", ACCEPT, False)
    table = count([dict(primary=phrases(SECTION), attachments={"a": a, "b": b}),
                   dict(primary=phrases(SECTION), attachments={})])
    assert table["events"] == 2 and table["filings"]["documents"] == 1 and table["documents"]["documents"] == 2
    assert table["filings"]["office"] == table["filings"]["departure"] == 1
    assert table["filings"]["together"] == table["filings"]["shared"] == 0
    assert table["paired"]["direct_missing"] == 1


def test_head_dates_not_a_publication_clock():
    assert dates("January 17, 2024 at 5:15 p.m. ET", ACCEPT)["relation"] == "same_day"
    assert dates("Jan. 17th, 2024 at 5:15 p.m. ET", ACCEPT)["clock"]
    assert dates("January 18, 2024", ACCEPT)["relation"] == "later"
    assert dates("February 30, 2024", ACCEPT)["relation"] == "no_day"
    assert dates("Jan. 16 2024 and February 28, 2024", ACCEPT)["relation"] == "ambiguous"
    assert dates("-" * 1000 + " Jan. 17 2024", ACCEPT)["relation"] == "no_day"

from picker_core.comparison import TextComparison, display_text


# @proves s-vc3003
# {#ut-vd1201}
def test_comparison_groups_hunks_and_exposes_unchanged_lines():
    y_context = b"same\n" * 15
    a_diff = TextComparison(
        y_context + b"old one\n" + y_context + b"end\n",
        y_context + b"new one\n" + y_context + b"new end\n",
    )
    a_leading, a_first, a_between, a_second = a_diff.sections
    assert a_leading.title == "12 unchanged lines"
    assert not a_leading.expanded
    assert a_first.title == "@@ -13,7 +13,7 @@"
    assert a_first.expanded
    assert a_between.title == "9 unchanged lines"
    assert not a_between.expanded
    assert a_second.title == "@@ -29,4 +29,4 @@"
    assert a_second.expanded
    a_row = list(a_between.rows)[-1]
    assert (a_row.kind, a_row.old, a_row.new, a_row.text, a_row.change) == (
        "context", 28, 28, "same", None,
    )
    assert [
        (a_row.old, a_row.new, a_row.text)
        for a_row in a_first.rows if a_row.kind != "context"
    ] == [(16, None, "old one"), (None, 16, "new one")]


# @proves s-vc3003
# {#ut-vd1202}
def test_hunk_ranges_number_insertions_and_deletions_from_empty_inputs():
    a_added = TextComparison(b"", b"\ncontent\n")
    assert a_added.sections[0].title == "@@ -0,0 +1,2 @@"
    assert [(a_row.new, a_row.text) for a_row in a_added.sections[0].rows] == [
        (1, ""), (2, "content"),
    ]
    a_removed = TextComparison(b"content", b"")
    assert a_removed.sections[0].title == "@@ -1 +0,0 @@"
    v_removed = [
        (a_row.old, a_row.text) for a_row in a_removed.sections[0].rows
    ]
    assert v_removed == [(1, "content")]


# @proves s-vx1107
# {#ut-vd1203}
def test_display_escapes_terminal_control_characters_and_keeps_tabs():
    assert display_text(b"literal\x1b[32m\trow\r\n") == (
        r"literal\x1b[32m" + "\t" + r"row\r\n"
    )


# @proves s-vc3003
# {#ut-vd1204}
def test_large_equal_prefix_and_suffix_stay_out_of_one_small_change():
    y_context = b"\n" * 900_000
    a_diff = TextComparison(
        y_context + b"old\n" + y_context,
        y_context + b"new\n" + y_context,
    )
    a_before, a_hunk, a_after = a_diff.sections
    assert a_before.title == a_after.title == "899997 unchanged lines"
    assert len(list(a_hunk.rows)) == 8
    assert a_diff.digits == 7


# @proves s-vc3003
# {#ut-vd1205}
def test_large_identical_inputs_offer_collapsed_context():
    y_content = b"same\n" * 1_000
    a_diff = TextComparison(y_content, y_content)
    a_notice, a_common = a_diff.sections
    assert list(a_notice.rows)[0].text == "No differences."
    assert a_common.title == "1000 unchanged lines"
    assert not a_common.expanded
    assert len(list(a_common.rows)) == 1_000


# @proves s-vc3003
# {#ut-vd1206}
def test_repeated_interior_does_not_hide_two_separate_hunks():
    y_context = b"\n" * 3_000 + b"anchor\n" + b"\n" * 3_000
    a_diff = TextComparison(
        b"old head\n" + y_context + b"old tail\n",
        b"new head\n" + y_context + b"new tail\n",
    )
    a_head, a_common, a_tail = a_diff.sections
    assert a_head.title == "@@ -1,4 +1,4 @@"
    assert a_common.title == "5995 unchanged lines"
    assert a_tail.title == "@@ -6000,4 +6000,4 @@"


# @proves s-vc3003
# {#ut-vd1207}
def test_nearby_changes_share_a_hunk():
    y_context = b"same\n" * 6
    a_diff = TextComparison(
        b"old head\n" + y_context + b"old tail\n",
        b"new head\n" + y_context + b"new tail\n",
    )
    assert len(a_diff.sections) == 1
    assert a_diff.sections[0].title == "@@ -1,8 +1,8 @@"

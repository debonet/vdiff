from picker_core.comparison import line_pairs


# @proves s-vc3002
# {#ut-vc3113}
def test_line_pairs_preserve_membership_order_and_original_endings():
    assert list(line_pairs(
        b"same\r\nold\n\nend",
        b"same\r\nnew\n\nend\n",
    )) == [
        (b"same\r\n", b"same\r\n"),
        (b"old\n", None),
        (None, b"new\n"),
        (b"\n", b"\n"),
        (b"end", None),
        (None, b"end\n"),
    ]
    assert list(line_pairs(b"", b"")) == []

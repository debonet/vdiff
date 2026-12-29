import tracemalloc

from merge_document import MergeDocument


# @proves s-vr7702
# {#ut-vr77d1}
def test_group_undo_restores_unterminated_line_after_compare():
    base = b"keep\r\nrepeat\r\nrepeat\r\nlast"
    added = b"insert a\r\ninsert b"
    document = MergeDocument(base, base + b"\n" + added)
    first_added = next(index for index, line in enumerate(document.lines)
                       if line.change == b"insert a\r\n")
    document.toggle_run(first_added, first_added + 2)
    assert document.result() == base + b"\n" + added

    selected = b"repeat\r\nlast\n"
    document.compare(selected)
    assert document.undo(selected)
    assert document.result() == base
    assert b"".join(line.change for line in document.lines
                    if line.change is not None) == selected
    assert not document.undo(selected)


# @proves s-vr7702
# {#ut-vr77d2}
def test_undo_restores_duplicate_occurrences_in_edit_order():
    base = b"start\nrepeat\r\nmiddle\nrepeat\r\nend\n"
    document = MergeDocument(base, base)
    document.toggle(1)
    document.toggle(3)
    assert document.result() == b"start\nmiddle\nend\n"

    selected = b"repeat\r\nstart\nrepeat\r\nend\n"
    document.compare(selected)
    assert document.undo(selected)
    assert document.result() == b"start\nmiddle\nrepeat\r\nend\n"
    assert document.undo(selected)
    assert document.result() == base
    assert not document.undo(selected)


# @proves s-vr7703
# {#ut-vr77d3}
def test_undo_reaches_the_start_of_a_long_edit_history():
    base = b"toggle\nanchor\n"
    document = MergeDocument(base, base)
    for _ in range(2048):
        document.toggle(0)

    for remaining in reversed(range(2048)):
        assert document.undo(base)
        assert document.result() == (b"anchor\n" if remaining % 2 else base)
    assert not document.undo(base)


# @proves s-vr7703
# {#ut-vr77d4}
def test_undo_retains_changed_text_instead_of_full_documents():
    base = b"x" * (128 * 1024) + b"\n"
    additions = b"".join(f"line {index}\n".encode() for index in range(128))
    document = MergeDocument(base, base + additions)

    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()
    try:
        before, _ = tracemalloc.get_traced_memory()
        for index in range(1, 129):
            document.toggle(index)
        after, _ = tracemalloc.get_traced_memory()
    finally:
        if not was_tracing:
            tracemalloc.stop()

    assert after - before < len(base) * 4
    assert document.result() == base + additions

import curses
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

import vmerge_app
from merge_document import MergeDocument
from picker_core import terminal
from vmerge_app import MergePicker


def _view(*contents):
    return MergePicker([
        SimpleNamespace(contents=data, path=Path(str(index)), label=str(index))
        for index, data in enumerate(contents, start=1)
    ])


def _colors(view):
    return [
        (row.parts[1][0][1] + " "
         + "".join(text for text, _ in row.parts[3:])[2:], row.parts[1][1])
        for row in view.rows
        if row.change is not None and len(row.parts) > 3
        and row.parts[1][0] in (" ✓ ", "   ")
    ]


def _gutter(view, line):
    mark, content = line[0], line[2:]
    return next(
        row.parts[2] for row in view.rows
        if row.change is not None and len(row.parts) > 3
        and row.parts[1][0] == f" {mark} "
        and content in "".join(text for text, _ in row.parts[3:])
    )


def _summaries(view):
    return [
        [row.parts[1][0][1], *"".join(text for text, _ in row.parts[2:]).split()]
        for row in view.rows if row.section is not None
    ]


def _summary_row(view, label):
    return next(
        index
        for index, row in enumerate(view.rows)
        if row.section is not None
        and label in "".join(text for text, _ in row.parts)
    )


# @proves s-vr8901
# {#ut-vr53n1}
def test_comparison_shows_line_numbers_for_each_side():
    view = _view(b"shared\noriginal\nend\n", b"shared\nreplacement\nend\n")
    assert _gutter(view, "✓ shared") == ("  1  1 ", "context")
    assert _gutter(view, "✓ original") == ("  2    ", "remove_accent")
    assert _gutter(view, "  replacement") == ("     2 ", "add_accent")
    assert _gutter(view, "✓ end") == ("  3  3 ", "context")


# @proves s-vr5302
# {#ut-vr53n2}
def test_comparison_updates_line_numbers_after_live_changes():
    view = _view(
        b"shared\noriginal\nend\n",
        b"shared\nreplacement\nend\n",
        b"intro\nshared\nreplacement\nend\n",
    )
    view.press(curses.KEY_DOWN)
    view.press(ord(" "))
    assert _gutter(view, "✓ end") == ("  2  3 ", "context")
    view.press(ord(" "))
    assert _gutter(view, "✓ replacement") == ("  2  2 ", "context")
    assert _gutter(view, "✓ end") == ("  3  3 ", "context")
    view.press(9)
    view.press(curses.KEY_DOWN)
    assert _gutter(view, "✓ shared") == ("  1  2 ", "context")
    assert _gutter(view, "✓ end") == ("  3  4 ", "context")


# @proves s-vr8901
# @proves s-vr5302
# {#ut-vr53n3}
def test_folded_sections_keep_following_line_numbers():
    middle = b"".join(f"shared {index}\n".encode() for index in range(100))
    view = _view(b"start old\n" + middle + b"end old\n",
                 b"start new\n" + middle + b"end new\n")
    view.resize(72, 30)
    assert _gutter(view, "✓ start old") == ("     1       ", "remove_accent")
    view.press(curses.KEY_RIGHT)
    view.press(10)
    assert _gutter(view, "  end new") == ("         102 ", "add_accent")


# @proves s-vr5303
# {#ut-vr53n4}
def test_wrapped_line_shows_numbers_only_on_first_row():
    content = b"a long content line wrapped by the narrow panel\nend\n"
    view = _view(content, content)
    view.resize(18, 10)
    rows = [row for row in view.rows if row.change == 0]
    assert len(rows) > 1
    assert rows[0].parts[2] == ("  1  1 ", "context")
    assert all(("  1  1 ", "context") not in row.parts for row in rows[1:])


# @proves s-vr4204
# @proves s-vr3107
# {#ut-vm1001}
def test_changed_lines_toggle_independently():
    document = MergeDocument(
        b"common\nold one\nold two\nend\n",
        b"common\nnew one\nnew two\nend\n",
    )
    assert document.result() == b"common\nold one\nold two\nend\n"
    document.toggle(1)
    document.toggle(3)
    assert document.result() == b"common\nold two\nnew two\nend\n"
    document.toggle(0)
    assert document.result() == b"old two\nnew two\nend\n"
    document.toggle(0)
    assert document.result() == b"common\nold two\nnew two\nend\n"


# @proves s-vr6503
# {#ut-vr65d1}
def test_toggling_run_keeps_bytes_for_additions_and_removes_whole_old_run():
    incoming = "new 1\r\nnew café\r\nnew three".encode()
    document = MergeDocument(b"anchor\r\n", b"anchor\r\n" + incoming)
    document.toggle_run(1, 4)
    assert document.result() == b"anchor\r\n" + incoming
    document.toggle_run(1, 4)
    assert document.result() == b"anchor\r\n"

    document = MergeDocument(b"one\r\ntwo\r\nthree\r\nanchor", b"anchor")
    document.toggle_run(0, 3)
    assert document.result() == b"anchor"


# @proves s-vr3107
# @proves s-vr3108
# {#ut-vmcmp1}
def test_comparison_against_another_file_preserves_the_live_merge():
    document = MergeDocument(b"original\n", b"replacement\n")
    document.toggle(0)
    document.toggle(0)
    document.compare(b"original\n")
    assert document.result() == b"replacement\n"
    assert [(line.merged, line.change) for line in document.lines] == [
        (b"replacement\n", None), (None, b"original\n"),
    ]


# @proves s-vm1107
# {#ut-vm1002}
@pytest.mark.parametrize(
    ("reference", "selected", "both"),
    [
        (b"keep\r\nold", b"keep\r\nnew\r\n", b"keep\r\nold\nnew\r\n"),
        (b"\xef\xbb\xbfcr\rhere\nelse", b"", b"\xef\xbb\xbfcr\rhere\nelse"),
        (b"", "café\n\n".encode(), "café\n\n".encode()),
        (b"same\r\n\n", b"same\r\n\n", b"same\r\n\n"),
        (b"", b"", b""),
    ],
)
def test_result_preserves_original_line_bytes(reference, selected, both):
    document = MergeDocument(reference, selected)
    assert document.result() == reference
    for index, line in enumerate(document.lines):
        if line.merged is None:
            document.toggle(index)
    assert document.result() == both
    for index in reversed(range(len(document.lines))):
        if document.lines[index].change is None:
            document.toggle(index)
    assert document.result() == selected


# @proves s-vr3101
# @proves s-vr3102
# @proves s-vr4201
# @proves s-vr4203
# @proves s-vr4204
# @proves s-vr3107
# @proves s-vr3108
# @proves s-vr6505
# @proves s-vr4208
# @proves s-vr5401
# {#ut-vm2001}
def test_toggle_and_switch_live_baseline():
    view = _view(b"shared\nold\n", b"shared\nnew\n", b"new\ntail\n")
    assert view.result() == b"shared\nold\n"
    assert view.lower_focus
    assert view.rows[view.active_row].change == 0
    assert view.marked is None
    assert view.preview_title == "Merge <- 2"
    assert _colors(view) == [
        ("✓ shared", "context"),
        ("✓ old", "remove"),
        ("  new", "add"),
    ]
    view.press(ord(" "))
    assert _colors(view)[0] == ("  shared", "add")
    view.press(ord(" "))
    assert _colors(view)[0] == ("✓ shared", "context")
    view.press(curses.KEY_DOWN)
    view.press(ord(" "))
    assert _colors(view) == [
        ("✓ shared", "context"), ("  new", "add"),
    ]
    assert view.rows[view.active_row].change == 1
    view.press(ord(" "))
    assert _colors(view)[1] == ("✓ new", "context")
    assert view.result() == b"shared\nnew\n"

    view.press(9)
    view.press(curses.KEY_LEFT)
    assert view.preview_title == "Merge <- 1"
    assert ("  old", "add") in _colors(view)
    assert ("✓ new", "remove") in _colors(view)
    assert view.result() == b"shared\nnew\n"
    view.press(9)
    view.press(curses.KEY_DOWN)
    view.press(curses.KEY_DOWN)
    assert view.rows[view.active_row].change == 2
    view.press(ord(" "))
    assert view.result() == b"shared\nnew\nold\n"
    view.press(9)
    view.press(ord("s"))
    assert view.action is None
    view.press(ord("m"))
    assert view.action == "save"


# @proves s-vr9303
# {#ut-vr93c1}
@pytest.mark.parametrize("numbers_visible", [True, False])
def test_removed_line_only_colors_the_prefix(numbers_visible):
    line = "abcdefghijklmnopqrstuvwxyz"
    view = _view(line.encode() + b"\n", b"")
    view.resize(18, 8)
    if not numbers_visible:
        view.press(ord("#"))

    first, *continuations = view.rows
    assert continuations
    assert first.parts[1] == (" ✓ ", "remove")
    if numbers_visible:
        assert first.parts[2] == ("  1    ", "remove_accent")
    n_body = 3 if numbers_visible else 2
    body = first.parts[n_body:] + [
        part for row in continuations for part in row.parts[1:]
    ]
    assert "".join(text for text, _ in body) == "  " + line
    assert {role for _, role in body} == {"context"}


# @proves s-vr5401
# {#ut-vr54t1}
def test_preview_title_displays_comparison_input_basename():
    view = _view(b"base\n", b"original\n", b"alternative\n")
    view.inputs[1].label = "assets/selected alias.txt"
    view.inputs[1].path = Path("/resolved/original-name.txt")
    view.inputs[2].label = "staged/fallback.txt"
    assert view.preview_title == "Merge <- selected alias.txt"
    view.press(9)
    view.press(curses.KEY_DOWN)
    assert view.preview_title == "Merge <- fallback.txt"
    view.inputs[2].label = "staged/fallback\tfile.txt"
    assert view.preview_title == r"Merge <- fallback\tfile.txt"


# @proves s-vr3102
# @proves s-vr4204
# @proves s-vr6505
# {#ut-vmwr01}
def test_cursor_navigates_and_toggles_wrapped_lines():
    content = b"abcdefghijklmn\nnext\nlast\nfourth\nfifth\n"
    view = _view(content, content)
    view.resize(20, 2)
    assert view.rows[0].section == 0
    assert view.rows[view.active_row].change == 0
    view.press(curses.KEY_DOWN)
    assert view.rows[0].change == view.rows[view.active_row].change == 0
    view.press(ord(" "))
    assert view.result() == b"next\nlast\nfourth\nfifth\n"
    assert view.rows[view.active_row].change == 0
    view.press(curses.KEY_NPAGE)
    assert view.rows[view.active_row].change == 2
    view.press(curses.KEY_PPAGE)
    assert view.rows[view.active_row].change == 0
    view.resize(40, 2)
    assert view.active_row == 0
    assert _colors(view)[0] == ("  abcdefghijklmn", "add")


# @proves s-vr7801
# @proves s-vr9401
# @proves s-vr9403
# @proves s-vr8901
# @proves s-vr6505
# {#ut-vr42f1}
def test_run_summaries_show_ranges_and_fold_by_kind():
    y_short = b"one\ntwo\nthree\nfour\n"
    assert not _summaries(_view(y_short, y_short))
    lead = b"first\nsecond\n"
    removed = b"old 1\nold 2\nold 3\nold 4\nold 5\nold 6\n"
    added = b"new 1\nnew 2\nnew 3\nnew 4\nnew 5\n"
    shared = b"shared 1\nshared 2\nshared 3\nshared 4\nshared 5\n"
    view = _view(lead + removed + shared + b"old tail\n",
                 lead + added + shared + b"new tail\n")
    view.resize(72, 30)
    assert _summaries(view) == [
        ["✓", "3-8", "6", "removed", "lines"],
        [" ", "3-7", "5", "added", "lines"],
        ["✓", "9-13", "8-12", "5", "shared", "lines"],
    ]
    assert _gutter(view, "✓ first") == ("    1    1 ", "context")
    assert _gutter(view, "✓ old 1") == ("    3      ", "remove_accent")
    assert _gutter(view, "  new 1") == ("         3 ", "add_accent")
    summaries = [row for row in view.rows if row.section is not None]
    assert [row.parts[2] for row in summaries] == [
        ("  3-8      ", "summary_accent"),
        ("       3-7 ", "summary_accent"),
        (" 9-13 8-12 ", "summary_accent"),
    ]
    assert all(
        [role for _, role in row.parts]
        == ["summary_accent", "summary", "summary_accent", "summary"]
        for row in summaries
    )
    assert ("✓ old 4", "remove") in _colors(view)
    assert ("✓ shared 3", "context") in _colors(view)
    view.press(curses.KEY_RIGHT)
    assert view.active_row == _summary_row(view, "6 removed lines")
    view.press(10)
    assert ("✓ old 4", "remove") not in _colors(view)
    view.press(curses.KEY_RIGHT)
    assert view.active_row == _summary_row(view, "5 added lines")
    view.press(curses.KEY_LEFT)
    view.press(10)
    assert ("✓ old 4", "remove") in _colors(view)
    assert view.result() == lead + removed + shared + b"old tail\n"


# @proves s-vr8903
# {#ut-vr89n1}
def test_number_toggle_reflows_wrapping_and_keeps_the_focused_row():
    content = b"abcdefghijklmn\nnext\nlast\nfourth\nfifth\n"
    view = _view(content, content)
    view.resize(20, 10)
    view.press(curses.KEY_DOWN)
    assert len([row for row in view.rows if row.change == 0]) == 2
    assert view.rows[view.active_row].change == 0

    view.press(ord("#"))
    rows = [row for row in view.rows if row.change == 0]
    assert rows == [view.rows[view.active_row]]
    assert "".join(text for text, _ in rows[0].parts) == "  ✓   abcdefghijklmn"
    assert _summaries(view) == [["✓", "5", "shared", "lines"]]

    view.press(curses.KEY_LEFT)
    assert view.rows[view.active_row].section == 0
    view.press(ord("#"))
    assert view.rows[view.active_row].section == 0
    assert len([row for row in view.rows if row.change == 0]) == 2
    assert _summaries(view) == [["✓", "1-5", "1-5", "5", "shared", "lines"]]
    assert view.result() == content


# @proves s-vr8903
# {#ut-vr89n2}
def test_number_visibility_survives_selection_preview_and_undo():
    base = b"head\ntail\n"
    view = _view(base, b"head\nchange\n", b"head\nother\n")
    view.press(ord(" "))
    view.press(9)
    view.press(ord("#"))
    view.press(curses.KEY_DOWN)
    assert view.result() == b"tail\n"
    assert view.preview_title == "Merge <- 3"

    view.press(ord("p"))
    assert [row.parts for row in view.rows] == [[("tail", "context")]]
    view.press(ord("u"))
    assert [row.parts for row in view.rows] == [
        [("head", "context")], [("tail", "context")],
    ]
    view.press(ord("p"))
    assert view.preview_title == "Merge <- 3"
    assert "".join(text for text, _ in view.rows[0].parts) == "  ✓   head"

    view.press(ord("p"))
    rows = view.rows
    view.press(ord("#"))
    assert view.rows == rows
    view.press(ord("p"))
    assert _gutter(view, "✓ head") == ("  1  1 ", "context")
    assert view.result() == base


# @proves s-vr9301
# {#ut-vr89c1}
def test_inclusion_marker_reserves_three_cells_on_rows_and_summaries():
    removed = b"old 1\nold 2\nold 3\nold 4\nold 5\n"
    added = b"new 1\nnew 2\nnew 3\nnew 4\nnew 5\n"
    view = _view(b"shared\n" + removed, b"shared\n" + added)
    view.resize(60, 15)
    for _ in range(2):
        marks = [row.parts[1][0] for row in view.rows]
        assert marks == [" ✓ "] * 7 + ["   "] * 6
        view.press(ord("#"))


# @proves s-vr6503
# @proves s-vr6504
# {#ut-vr65g1}
def test_clicking_added_summary_toggles_group_and_coalesces_live_runs():
    before = b"head\nold line\nanchor\n"
    new_lines = "new one\nnew café\r\nnew three\nnew four\nnew five\n".encode()
    view = _view(before, b"head\n" + new_lines + b"anchor\n")
    view.resize(72, 30)
    view.click_row(_summary_row(view, "5 added lines"))
    assert view.result() == b"head\nold line\n" + new_lines + b"anchor\n"
    assert _summaries(view) == [
        ["✓", "3-8", "2-7", "6", "shared", "lines"],
    ]
    assert ("✓ new one", "context") in _colors(view)
    assert ("✓ new three", "context") in _colors(view)
    view.click_row(_summary_row(view, "6 shared lines"))
    assert view.result() == b"head\nold line\n"
    assert _summaries(view) == [[" ", "2-7", "6", "added", "lines"]]


# @proves s-vr6503
# @proves s-vr6505
# {#ut-vr65g2}
def test_space_on_folded_removed_run_excludes_all_its_lines():
    unchanged = b"anchor\n"
    removed = b"first old\nsecond old\nthird old\nfourth old\nfifth old\n"
    view = _view(removed + unchanged, unchanged)
    view.press(curses.KEY_LEFT)
    view.press(10)
    assert ("✓ first old", "remove") not in _colors(view)
    view.press(ord(" "))
    assert view.result() == unchanged
    assert not _summaries(view)
    assert ("✓ anchor", "context") in _colors(view)


# @proves s-vr6504
# @proves s-vr6506
# {#ut-vr65l1}
def test_clicking_wrapped_line_updates_runs_and_matches_space():
    line = b"third wrapped long line with different content\n"
    content = b"one\ntwo\n" + line + b"four\nfive\n"
    view = _view(content, content)
    view.resize(22, 20)
    before = _summaries(view)
    positions = [n for n, row in enumerate(view.rows) if row.change == 2]
    assert len(positions) > 1
    view.click_row(positions[1])
    assert view.result() == b"one\ntwo\nfour\nfive\n"
    assert not _summaries(view)
    view.press(ord(" "))
    assert view.result() == content
    assert _summaries(view) == before


# @proves s-vr6504
# {#ut-vr65l2}
def test_new_summary_appears_at_the_visible_top_after_recovery():
    before = b"first\nrecover me\nthird\nfourth\nfifth\n"
    view = _view(before, b"first\nthird\nfourth\nfifth\n")
    view.press(curses.KEY_DOWN)
    view.press(ord(" "))
    view.press(9)
    view.press(curses.KEY_UP)
    view.press(9)
    view.press(curses.KEY_DOWN)
    view.press(ord(" "))
    assert view.result() == before
    assert view.rows[0].section is not None
    assert _summaries(view) == [
        ["✓", "1-5", "1-5", "5", "shared", "lines"],
    ]


# @proves s-vr4210
# @proves s-vr7601
# {#ut-vr42p1}
def test_plain_preview_scrolls_and_restores_comparison():
    view = _view(b"shared\nold\nlast\n", b"shared\nnew\nlast\n")
    view.press(curses.KEY_DOWN)
    view.press(ord(" "))
    before = view.rows[view.active_row]
    s_comparison_title = view.preview_title
    view.press(ord("p"))
    assert view.plain_preview
    assert view.preview_title == "preview of merged file"
    view.resize(40, 1)
    assert view.rows[0].parts == [("shared", "context")]
    view.press(curses.KEY_DOWN)
    assert view.rows[0].parts == [("last", "context")]
    view.press(ord("p"))
    assert not view.plain_preview
    assert view.preview_title == s_comparison_title
    assert view.rows[view.active_row] == before
    assert view.result() == b"shared\nlast\n"


# @proves s-vr9206
# @proves s-vr7702
# {#ut-vr77u1}
def test_undo_restores_last_edit_with_current_comparison():
    base = b"shared\nold\n"
    view = _view(base, b"shared\nnew\n", b"intro\nshared\nthird\n")
    view.press(curses.KEY_DOWN)
    view.press(ord(" "))
    assert view.result() == b"shared\n"
    view.press(9)
    view.press(curses.KEY_DOWN)
    view.press(ord("u"))
    assert view.result() == base
    assert view.preview_title == "Merge <- 3"
    assert ("✓ old", "remove") in _colors(view)
    view.press(ord("u"))
    assert view.result() == base


# @proves s-vr9206
# @proves s-vr7702
# {#ut-vr77u2}
@pytest.mark.parametrize("undo_key", [ord("u"), 26])
def test_undo_group_from_preview_keeps_preview_and_refreshes_text(undo_key):
    base = b"head\n"
    added = b"new 1\nnew 2\nnew 3\nnew 4\nnew 5\n"
    view = _view(base, base + added)
    view.click_row(_summary_row(view, "5 added lines"))
    assert view.result() == base + added
    view.press(ord("p"))
    view.resize(40, 1)
    view.press(curses.KEY_DOWN)
    assert view.rows[0].parts == [("new 1", "context")]
    view.press(undo_key)
    assert view.plain_preview
    assert view.preview_title == "preview of merged file"
    assert view.rows[0].parts == [("head", "context")]
    assert view.result() == base
    view.press(ord("p"))
    assert ("  new 1", "add") in _colors(view)


# @proves s-vr4209
# {#ut-vr42o1}
@pytest.mark.parametrize("fail", [False, True])
def test_open_uses_private_snapshot_of_current_merge(tmp_path, monkeypatch, fail):
    base = tmp_path / "base.txt"
    focused = tmp_path / "focused.py"
    base.write_bytes(b"old\nshared\n")
    focused.write_bytes(b"new\nshared\n")
    view = _view(base.read_bytes(), focused.read_bytes())
    view.inputs[0].path = base
    view.inputs[1].path = focused
    view.press(ord(" "))
    opened = []

    def open_snapshot(path):
        opened.append(path)
        assert path.suffix == ".txt"
        assert path.read_bytes() == b"shared\n"
        assert path.stat().st_mode & 0o777 == 0o600
        if fail:
            raise OSError("cannot open files")

    monkeypatch.setattr(
        vmerge_app,
        "mkstemp",
        lambda **kwargs: tempfile.mkstemp(dir=tmp_path, **kwargs),
        raising=False,
    )
    monkeypatch.setattr(vmerge_app, "launch_associated", open_snapshot,
                        raising=False)
    view.press(ord("o"))
    assert len(opened) == 1
    assert opened[0].exists() is not fail
    assert ("cannot open files" in view.status) is fail
    assert base.read_bytes() == b"old\nshared\n"
    assert focused.read_bytes() == b"new\nshared\n"


# @proves s-vd1006
# {#ut-vmcan1}
def test_escape_cancels_from_file_list():
    view = _view(b"original\n", b"change\n")
    view.press(9)
    view.press(27)
    assert view.action == "cancel"


# @proves s-vr8906
# @proves s-vd1006
# {#ut-vr89q1}
@pytest.mark.parametrize("preview", [False, True])
@pytest.mark.parametrize("quit_key", [ord("q"), 27])
def test_footer_omits_quit_hint_while_quit_keys_cancel(preview, quit_key):
    view = _view(b"original\n", b"change\n")
    if preview:
        view.press(ord("p"))
    footer = " ".join(view.shortcut_rows(77, 8)).split()
    assert not {"q", "Esc", "quit", "cancel"}.intersection(footer)
    view.press(quit_key)
    assert view.action == "cancel"


# @proves s-vr9101
# @proves s-vr9203
# @proves s-vr9209
# {#ut-vr91f1}
def test_footer_aligns_shortcuts_in_comparison_file_list_and_preview():
    view = _view(b"original\n", b"change\n")
    rows = view.shortcut_rows(77, 8)
    assert rows[0].index(" - merge") == rows[1].index(" - undo")
    assert rows[0].index(" - change lines") == rows[1].index(" - collapse")
    assert "space - toggle inclusion" in " ".join(rows)
    assert "ctrl-z - undo" in rows[1]
    assert "o - open" in " ".join(rows)
    assert "# - line nums" in " ".join(rows)
    assert "←/→ - goto section" in " ".join(rows)

    reflowed = view.shortcut_rows(55, 8)
    assert all(len(row) <= 55 for row in reflowed)
    assert sum(row.count(" - ") for row in reflowed) == 11

    narrow_rows = view.shortcut_rows(37, 2)
    assert len(narrow_rows) <= 2
    assert all(len(row) <= 37 for row in narrow_rows)
    assert "ctrl-z - undo" in " ".join(narrow_rows)

    view.press(9)
    file_hints = " ".join(view.shortcut_rows(77, 8))
    assert "tab - comparison" in file_hints
    assert "ctrl-z - undo" in file_hints
    assert "# - line nums" in file_hints
    assert "toggle inclusion" not in file_hints

    view.press(ord("p"))
    preview_hints = " ".join(view.shortcut_rows(77, 8))
    assert "p - comparison" in preview_hints
    assert "ctrl-z - undo" in preview_hints
    assert "↑/↓ - scroll" in preview_hints
    assert "toggle inclusion" not in preview_hints


# @proves s-vr9202
# {#ut-vr92f1}
@pytest.mark.parametrize(("width", "height"), [(77, 3), (107, 2), (192, 1)])
def test_footer_fits_complete_shortcut_list_in_fewer_rows(width, height):
    view = _view(b"original\n", b"change\n")
    rows = view.shortcut_rows(width, 8)
    assert len(rows) == height
    assert max(map(len, rows)) <= width
    assert sum(row.count(" - ") for row in rows) == 11


# @proves s-vr9205
# {#ut-vr92f2}
def test_footer_does_not_publish_an_undo_button():
    view = _view(b"original\n", b"change\n")
    assert getattr(view, "footer_button", None) is None


# @proves s-vr3107
# @proves s-vr6505
# {#ut-vmemp1}
def test_removing_only_line_leaves_an_empty_merge():
    view = _view(b"last\n", b"")
    view.press(ord(" "))
    assert view.result() == b""
    assert view.active_row == -1
    assert not view.rows
    view.press(curses.KEY_DOWN)
    view.press(ord(" "))
    view.press(9)
    view.press(curses.KEY_UP)
    view.press(9)
    assert _colors(view) == [("  last", "add")]


# @proves s-vd1005
# @proves s-vd1006
# @proves s-vr4208
# {#ut-vm2003}
@pytest.mark.parametrize("finish", ["m", "q", "\x1b"])
def test_cli_writes_only_an_accepted_merge(tmp_path, capsysbinary, monkeypatch,
                                         finish):
    base, change = [tmp_path / label for label in ("base", "change")]
    base.write_bytes(b"original\r\n")
    change.write_bytes(b"change\n")
    monkeypatch.setattr(
        terminal, "run_terminal", lambda view: view.press(ord(finish)),
    )
    accepted = finish == "m"
    assert vmerge_app.main([str(base), str(change)]) == (0 if accepted else 1)
    stdout, stderr = capsysbinary.readouterr()
    assert stdout == (b"original\r\n" if accepted else b"")
    assert stderr == b""


# @proves s-vm1108
# {#ut-vmvl01}
@pytest.mark.parametrize(
    ("contents", "message"),
    [(b"binary\0file", "UTF-8"), (b"x" * 2_000_001, "2,000,000")],
)
def test_merge_rejects_binary_and_oversize_before_screen(
    tmp_path, capsysbinary, monkeypatch, contents, message,
):
    base, change = [tmp_path / label for label in ("base", "change")]
    base.write_bytes(b"original\n")
    change.write_bytes(contents)
    monkeypatch.setattr(
        terminal, "run_terminal", lambda _: pytest.fail("terminal was started"),
    )
    assert vmerge_app.main([str(base), str(change)]) == 1
    stdout, stderr = capsysbinary.readouterr()
    assert stdout == b""
    assert message.encode() in stderr

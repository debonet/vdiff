import curses
from pathlib import Path

import pytest

import vdiff_app
from picker_core import terminal
from picker_core.media import FileMedia


@pytest.fixture
def paths(tmp_path):
    v_path = [tmp_path / s_name for s_name in ("base", "other", "third")]
    for x_path, y_text in zip(
        v_path, (b"shared\nold\n", b"shared\nnew\n", b"new\ntail\n")
    ):
        x_path.write_bytes(y_text)
    return v_path


# @proves s-vx1101
# @proves s-vx1102
# @proves s-vx1104
# @proves s-vx1114
# {#ut-vd2002}
def test_compare_navigation(paths):
    va_input = terminal.read_inputs(paths)
    a_pair = vdiff_app.DiffPicker(va_input[:2])
    assert (a_pair.marked, a_pair.selected, a_pair.lower_focus) == (0, 1, True)
    a_view = vdiff_app.DiffPicker(va_input)
    assert (a_view.marked, a_view.selected, a_view.lower_focus) == (0, 1, False)
    a_view.press(curses.KEY_DOWN)
    assert a_view.selected == 2
    a_view.press(curses.KEY_RIGHT)
    assert a_view.selected == 2
    a_view.press(ord(" "))
    assert a_view.marked == 2
    assert a_view.comparison.sections[0].rows[0].text == "new"
    a_view.press(curses.KEY_UP)
    a_view.press(ord("m"))
    assert a_view.marked == 1
    a_view.press(9)
    assert a_view.lower_focus
    a_view.press(9)
    assert not a_view.lower_focus
    a_view.press(10)
    assert a_view.action == "close"
    a_pair.press(27)
    assert a_pair.action == "close"


# @proves s-vx1108
# @proves s-vx1109
# {#ut-vd2003}
def test_lower_comparison_folds_and_scrolls(paths):
    paths[0].write_text("before\n" + "ordinary\n" * 25 + "before\n")
    paths[1].write_text(
        "after" * 30 + "\n" + "ordinary\n" * 25 + "after\n"
    )
    a_view = vdiff_app.DiffPicker(terminal.read_inputs(paths[:2]))
    a_view.resize(40, 5)
    assert sum("after" in str(a_row.parts) for a_row in a_view.rows) > 2
    assert [a_section.expanded for a_section in a_view.comparison.sections] == [
        True, False, True,
    ]
    a_view.press(curses.KEY_DOWN)
    assert a_view.offset == 1
    a_view.press(curses.KEY_NPAGE)
    assert a_view.offset == 6
    a_view.press(curses.KEY_RIGHT)
    a_view.press(10)
    assert a_view.comparison.sections[1].expanded
    a_view.press(curses.KEY_RIGHT)
    a_view.press(ord(" "))
    assert not a_view.comparison.sections[2].expanded
    a_view.press(curses.KEY_PPAGE)
    assert a_view.offset < len(a_view.rows) - 1


# @proves s-vx9501
# {#ut-vd95s1}
def test_comparison_displays_file_text_without_synthetic_signs(paths):
    paths[0].write_bytes(b"shared\nold\n-real\n")
    paths[1].write_bytes(b"shared\nnew\n+real\n")
    a_view = vdiff_app.DiffPicker(terminal.read_inputs(paths[:2]))

    assert [
        ("".join(s_text for s_text, _ in a_row.parts[2:]), a_row.parts[1][1])
        for a_row in a_view.rows if a_row.section is None
    ] == [
        ("shared", "context"),
        ("old", "remove"),
        ("-real", "remove"),
        ("new", "add"),
        ("+real", "add"),
    ]


# @proves s-vx1004
# {#ut-vd2004}
def test_cli_closes_without_file_data(paths, capsys, monkeypatch):
    monkeypatch.chdir(paths[0].parent)
    paths[0].rename("-base")
    monkeypatch.setattr(
        terminal, "run_terminal", lambda a_view: a_view.press(ord("q")),
    )
    assert vdiff_app.main(["--", "-base", "other"]) == 0
    assert capsys.readouterr().out == ""
    assert Path("-base").read_bytes() == b"shared\nold\n"
    assert paths[1].read_bytes() == b"shared\nnew\n"


# @proves s-vx1106
# {#ut-vd2005}
def test_compare_files_previews_only_the_marked_selection(paths, monkeypatch):
    a_base, a_other, _ = terminal.read_inputs(paths)
    a_preview = vdiff_app.compare_files(a_base, a_base)
    assert [a_row.text for a_row in a_preview.sections[0].rows] == [
        "shared", "old",
    ]
    a_diff = vdiff_app.compare_files(a_base, a_other)
    assert [(a_row.kind, a_row.text)
            for a_section in a_diff.sections for a_row in a_section.rows] == [
        ("context", "shared"), ("remove", "old"), ("add", "new"),
    ]

    paths[1].write_bytes(b"x" * 2_000_001)
    a_base, a_other, _ = terminal.read_inputs(paths)
    a_diff = vdiff_app.compare_files(a_base, a_other)
    assert "2,000,000" in a_diff.sections[0].rows[0].text

    paths[1].write_bytes(b"\0sample")
    a_base, a_other, _ = terminal.read_inputs(paths)
    a_diff = vdiff_app.compare_files(a_base, a_other)
    assert [a_row.text for a_row in a_diff.sections[0].rows] == [
        "Size: 7 bytes", "Marked: 11 bytes", "Difference: -4 bytes",
    ]
    a_preview = vdiff_app.compare_files(a_other, a_other)
    assert [a_row.text for a_row in a_preview.sections[0].rows] == [
        "Size: 7 bytes",
    ]

    x_image = object()
    monkeypatch.setattr(a_base, "media", FileMedia(10, True, x_image))
    monkeypatch.setattr(a_other, "media", FileMedia(10, True, x_image))
    assert vdiff_app.compare_files(a_base, a_other).image.marked is x_image
    assert vdiff_app.compare_files(a_base, a_base).image.marked is None

import fcntl
import os
import pty
import re
import select
import struct
import subprocess
import termios
import time
from contextlib import contextmanager
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
REPAINT_START = b"\x1b7"
REPAINT_END = b"\x1b[0m\x1b8"
RGB_PART = re.compile(
    rb"\x1b\[(\d+);(\d+)H\x1b\[38;2;(\d+;\d+;\d+);"
    rb"48;2;(\d+;\d+;\d+)m([^\x1b]*)"
)
VDIFF_REMOVAL = (252, 236, 234)
VDIFF_REMOVAL_ACCENT = (247, 208, 204)
VDIFF_ADDITION = (224, 250, 227)
VMERGE_SUMMARY_LIGHT = (23, 72, 122)
MARKER_COLUMN = 3
DOWN = b"\x1bOB"
UP = b"\x1bOA"
RIGHT = b"\x1bOC"


class Terminal:
    def __init__(self, descriptor, child):
        self.descriptor = descriptor
        self.child = child
        self.pending = bytearray()
        self.sgr_mouse = False
        self.painted_rows = {}
        self.painted_foregrounds = {}

    def send(self, keys):
        os.write(self.descriptor, keys)

    def read_through(self, ending):
        deadline = time.monotonic() + 5
        while (offset := self.pending.find(ending)) < 0:
            if time.monotonic() >= deadline or self.child.poll() is not None:
                pytest.fail(
                    f"No terminal sequence {ending!r}: "
                    f"{bytes(self.pending[-1500:])!r}"
                )
            if select.select([self.descriptor], [], [], 0.1)[0]:
                self.pending.extend(os.read(self.descriptor, 65_536))
        data = bytes(self.pending[:offset + len(ending)])
        del self.pending[:offset + len(ending)]
        return data

    def frame(self, keys=None):
        if keys is not None:
            self.send(keys)
        normal = self.read_through(REPAINT_START)
        self.sgr_mouse = self.sgr_mouse or b"1006" in normal
        data = self.read_through(REPAINT_END)
        rows = {}
        foregrounds = {}
        for part in RGB_PART.finditer(data):
            raw_row, raw_column, foreground, background, value = part.groups()
            row, column = int(raw_row), int(raw_column)
            rows.setdefault(row, []).append((
                column, tuple(map(int, background.split(b";"))),
                value.decode("utf-8"),
            ))
            foregrounds[row, column] = tuple(map(int, foreground.split(b";")))
        self.painted_rows = rows
        self.painted_foregrounds = foregrounds
        return list(rows.values()), normal

    def click_at(self, column, row):
        if self.sgr_mouse:
            press = f"\x1b[<0;{column};{row}M".encode()
            release = f"\x1b[<0;{column};{row}m".encode()
        else:
            position = bytes((column + 32, row + 32))
            press = b"\x1b[M " + position
            release = b"\x1b[M#" + position
        self.send(press + release)

    def click_painted_row(self, fragment, expected, row_offset=0):
        row = next(
            row for row, parts in self.painted_rows.items()
            if fragment in "".join(value for _, _, value in sorted(parts))
        )
        self.click_at(5, row + row_offset)
        for _ in range(3):
            frame = self.frame()
            if paint_contains(frame, expected):
                return frame
        pytest.fail(f"Clicking {fragment!r} did not display {expected!r}")

    def finish(self, key):
        self.send(key)
        deadline = time.monotonic() + 5
        while self.child.poll() is None and time.monotonic() < deadline:
            if select.select([self.descriptor], [], [], 0.1)[0]:
                os.read(self.descriptor, 65_536)
        return self.child.communicate(timeout=1)


@contextmanager
def terminal_for(program, *paths, background=b"eeee/eeee/eeee"):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 26, 110, 0, 0))
    env = dict(
        os.environ, TERM="xterm-256color", COLORTERM="truecolor",
        TERM_PROGRAM="", COLORFGBG="",
    )
    with subprocess.Popen(
        [ROOT / program, *paths], stdin=slave, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, env=env, start_new_session=True,
    ) as child:
        try:
            terminal = Terminal(master, child)
            terminal.sgr_mouse = b"1006" in terminal.read_through(b"\x1b]11;?")
            terminal.send(b"\x1b]11;rgb:" + background + b"\x07")
            yield terminal
        finally:
            if child.poll() is None:
                child.kill()
            os.close(slave)
            os.close(master)


def assert_colored_line(frame, fragment, background, check, numbers=None):
    marker = f" {check} "
    for parts in frame[0]:
        text = "".join(value for _, _, value in sorted(parts))
        if fragment not in text:
            continue
        if numbers is not None:
            assert any(value == numbers for _, _, value in parts), text
        assert any(
            rgb == background
            and column <= MARKER_COLUMN
            and value.startswith(marker, MARKER_COLUMN - column)
            for column, rgb, value in parts
        ), text
        return
    pytest.fail(f"No visible line containing {fragment!r}: {frame[0]!r}")


def paint_contains(frame, fragment):
    return any(fragment in "".join(value for _, _, value in sorted(parts))
               for parts in frame[0])


def painted_removal_gutters(frame):
    return {
        gutter
        for parts in frame[0]
        if (MARKER_COLUMN, VDIFF_REMOVAL, " ✓ ") in parts
        for column, rgb, gutter in parts
        if column == MARKER_COLUMN + 3 and rgb == VDIFF_REMOVAL_ACCENT
    }


def painted_column(frame, fragment):
    for parts in frame[0]:
        for column, _, text in parts:
            if fragment in text:
                return column + text.index(fragment)
    pytest.fail(f"No painted text {fragment!r}: {frame[0]!r}")


# @proves s-vr3101
# @proves s-vr3102
# @proves s-vr4201
# @proves s-vr9303
# @proves s-vr4203
# @proves s-vr4204
# @proves s-vr8901
# @proves s-vr5302
# @proves s-vr5401
# @proves s-vr3107
# @proves s-vr3108
# @proves s-vr4208
# @proves s-vd1005
# @proves s-vd1006
# @proves s-vr8906
# @proves s-vr9301
# @proves s-vc3001
# {#it-vm2002}
@pytest.mark.parametrize("finish", [b"m", b"q", b"\x1b"])
def test_live_terminal_updates_colors_and_recovers_lines(tmp_path, finish):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    third = tmp_path / "third.txt"
    tail = b"shared-tail\nshared-more\nshared-end\n"
    base = b"shared-head\nfrom-first\n" + tail
    first.write_bytes(base)
    second.write_bytes(b"shared-head\nfrom-second\n" + tail)
    third.write_bytes(b"shared-head\nfrom-third\n" + tail)

    with terminal_for("vmerge", first, second, third) as terminal:
        initial = terminal.frame()
        assert b"Merge <- second.txt" in initial[1]
        assert not re.search(rb"\bq (?:- )?(?:cancel|quit|close)\b", initial[1])
        assert b"shared-head" in initial[1]
        assert not paint_contains(initial, "shared-head")
        assert b"from-first" in initial[1]
        assert not paint_contains(initial, "from-first")
        assert painted_removal_gutters(initial) == {"  2    "}
        assert_colored_line(initial, "from-second", VDIFF_ADDITION, " ",
                            numbers="     2 ")
        without_head = terminal.frame(b" ")
        assert_colored_line(without_head, "shared-head", VDIFF_ADDITION, " ",
                            numbers="     1 ")
        assert painted_removal_gutters(without_head) == {"  1    "}
        assert not paint_contains(terminal.frame(b" "), "shared-head")
        terminal.frame(DOWN)
        after_remove = terminal.frame(b" ")
        assert not painted_removal_gutters(after_remove)
        terminal.frame(b"\t")
        assert_colored_line(terminal.frame(DOWN), "from-third", VDIFF_ADDITION,
                            " ")
        terminal.frame(UP)
        assert_colored_line(terminal.frame(UP), "from-first", VDIFF_ADDITION,
                            " ")
        terminal.frame(b"\t")
        terminal.frame(DOWN)
        assert not paint_contains(terminal.frame(b" "), "from-first")

        stdout, stderr = terminal.finish(finish)
        assert stdout == (base if finish == b"m" else b"")
        assert stderr == b""
        assert terminal.child.returncode == (0 if finish == b"m" else 1)
    assert first.read_bytes() == base


# @proves s-vr7801
# @proves s-vr6505
# @proves s-vr4208
# @proves s-vr4210
# @proves s-vr7601
# @proves s-vc7601
# {#it-vr4201}
def test_merge_terminal_folds_and_previews_the_live_result(tmp_path):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_bytes(b"shared-head\npreview-tail\n")
    second.write_bytes(
        b"shared-head\nincoming-one\nincoming-two\nincoming-three\n"
        b"incoming-four\nincoming-five\npreview-tail\n"
    )

    with terminal_for("vmerge", first, second) as terminal:
        initial = terminal.frame()
        assert_colored_line(initial, "5 added lines", VMERGE_SUMMARY_LIGHT, " ")
        terminal.frame(RIGHT)
        assert not paint_contains(terminal.frame(b"\r"), "incoming-one")
        assert_colored_line(terminal.frame(b"\r"), "incoming-one",
                            VDIFF_ADDITION, " ")
        terminal.frame(DOWN)
        assert not paint_contains(terminal.frame(b" "), "4 added lines")
        terminal.frame(b"s")

        terminal.send(b"p")
        preview = terminal.read_through(b"preview-tail")
        assert b"Files" in preview
        assert b"first.txt" in preview
        assert b"second.txt" in preview
        assert b"preview of merged file" in preview
        assert b"shared-head" in preview
        assert b"incoming-one" in preview
        assert b"incoming-two" not in preview
        assert "✓".encode() not in preview
        assert b"@@" not in preview
        assert REPAINT_START not in preview
        assert_colored_line(terminal.frame(b"p"), "incoming-two", VDIFF_ADDITION,
                            " ")
        stdout, stderr = terminal.finish(b"m")
        assert stdout == b"shared-head\nincoming-one\npreview-tail\n"
        assert stderr == b""
        assert terminal.child.returncode == 0


# @proves s-vc7705
# @proves s-vr7801
# @proves s-vr9401
# @proves s-vr8901
# @proves s-vr8903
# @proves s-vr9301
# @proves s-vr6503
# @proves s-vr6504
# @proves s-vr6506
# {#it-vr65t1}
def test_click_toggles_lines_and_blue_run_summaries(tmp_path):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    shared_head = b"fixed-one\nfixed-two\n"
    red_lines = (
        b"remove-one\nremove-two\nremove-three\nremove-four\n"
        b"remove-five\nremove-six\n"
    )
    green_lines = b"added-one\nadded-two\nadded-three\nadded-four\nadded-five\n"
    shared_tail = b"shared-tail\n"
    first.write_bytes(shared_head + red_lines + shared_tail)
    second.write_bytes(shared_head + green_lines + shared_tail)

    with terminal_for("vmerge", first, second) as terminal:
        initial = terminal.frame()
        assert_colored_line(initial, "6 removed lines", VMERGE_SUMMARY_LIGHT, "✓",
                            numbers=" 3-8     ")
        assert_colored_line(initial, "5 added lines", VMERGE_SUMMARY_LIGHT, " ",
                            numbers="     3-7 ")
        assert b"remove-one" in initial[1]
        assert not paint_contains(initial, "remove-one")
        assert "   3     " in painted_removal_gutters(initial)
        assert_colored_line(initial, "added-one", VDIFF_ADDITION, " ",
                            numbers="       3 ")
        fragments = ("6 removed lines", "5 added lines", "added-one")
        c_columns = {painted_column(initial, fragment) for fragment in fragments}
        assert len(c_columns) == 1
        n_shown = c_columns.pop()

        hidden = terminal.frame(b"#")
        assert not paint_contains(hidden, "3-8")
        assert not paint_contains(hidden, "3-7")
        assert {painted_column(hidden, fragment) for fragment in fragments} == {
            n_shown - len(" 3-8     "),
        }

        shown = terminal.frame(b"#")
        assert_colored_line(shown, "6 removed lines", VMERGE_SUMMARY_LIGHT, "✓",
                            numbers=" 3-8     ")
        after_line = terminal.click_painted_row("6 removed lines", "5 removed lines",
                                                row_offset=2)
        assert_colored_line(after_line, "5 removed lines", VMERGE_SUMMARY_LIGHT, "✓",
                            numbers=" 3-7     ")
        assert len(painted_removal_gutters(after_line)) == 5

        after_run = terminal.click_painted_row("5 added lines", "6 shared lines")
        assert_colored_line(after_run, "6 shared lines", VMERGE_SUMMARY_LIGHT, "✓",
                            numbers=" 8-13  3-8 ")
        assert not paint_contains(after_run, "5 added lines")
        stdout, stderr = terminal.finish(b"m")
        assert stdout == (
            shared_head + red_lines.replace(b"remove-two\n", b"") + green_lines
            + shared_tail
        )
        assert stderr == b""
        assert terminal.child.returncode == 0


# @proves s-vr9403
# {#it-vr94c1}
@pytest.mark.parametrize(
    ("terminal_background", "ink", "blue", "accent"),
    [
        (b"eeee/eeee/eeee", (255, 255, 255), VMERGE_SUMMARY_LIGHT,
         (16, 55, 98)),
        (b"1111/1111/1111", (14, 24, 36), (107, 194, 255), (69, 163, 230)),
    ],
    ids=["light", "dark"],
)
def test_vmerge_blue_summary_uses_inverted_theme_colors(
    tmp_path, terminal_background, ink, blue, accent,
):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_bytes(b"one\ntwo\nthree\nfour\nfive\n")
    second.write_bytes(first.read_bytes())

    with terminal_for("vmerge", first, second,
                      background=terminal_background) as terminal:
        terminal.frame()
        row, parts = next(
            (row, parts) for row, parts in terminal.painted_rows.items()
            if any("5 shared lines" in text for _, _, text in parts)
        )
        labels = {"✓", "1-5 1-5", "5 shared lines"}
        colors = [
            (text.strip(), terminal.painted_foregrounds[row, column], background)
            for column, background, text in parts if text.strip() in labels
        ]
        assert colors == [
            ("✓", ink, blue), ("1-5 1-5", ink, accent),
            ("5 shared lines", ink, blue),
        ]
        assert terminal.finish(b"q") == (b"", b"")


# @proves s-vr9205
# @proves s-vr9206
# @proves s-vr7702
# {#it-vr77i1}
def test_undo_reverses_group_after_switching_files_and_previewing(tmp_path):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    third = tmp_path / "third.txt"
    head, tail = b"shared-head\n", b"shared-tail\n"
    added = b"".join(f"incoming-{i}\n".encode() for i in range(1, 6))
    first.write_bytes(head + tail)
    second.write_bytes(head + added + tail)
    third.write_bytes(head + b"third-only\n" + tail)

    with terminal_for("vmerge", first, second, third) as terminal:
        initial = terminal.frame()
        assert_colored_line(initial, "5 added lines", VMERGE_SUMMARY_LIGHT, " ")
        assert b"[u Undo]" not in initial[1]
        terminal.click_painted_row("5 added lines", "7 shared lines")
        terminal.frame(b"\t")
        assert_colored_line(terminal.frame(DOWN), "5 removed lines",
                            VMERGE_SUMMARY_LIGHT, "✓")
        terminal.send(b"p")
        preview = terminal.read_through(b"shared-tail")
        assert b"preview of merged file" in preview
        assert b"incoming-5" in preview

        terminal.send(b"u")
        after_undo = terminal.frame(b"p")
        assert b"[u Undo]" not in preview + after_undo[1]
        assert_colored_line(after_undo, "third-only", VDIFF_ADDITION, " ")
        assert not paint_contains(after_undo, "incoming-5")
        stdout, stderr = terminal.finish(b"m")
        assert stdout == head + tail
        assert stderr == b""
        assert terminal.child.returncode == 0


# @proves s-vr9101
# @proves s-vr9206
# @proves s-vc9102
# {#it-vr91u1}
def test_terminal_lists_ctrl_z_and_undoes_with_it(tmp_path):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    base = b"shared-head\nold-line\n"
    first.write_bytes(base)
    second.write_bytes(b"shared-head\nnew-line\n")

    with terminal_for("vmerge", first, second) as terminal:
        initial = terminal.frame()
        assert b"m - merge" in initial[1]
        assert b"ctrl-z - undo" in initial[1]
        terminal.frame(DOWN)
        edited = terminal.frame(b" ")
        assert not painted_removal_gutters(edited)
        restored = terminal.frame(b"\x1a")
        assert painted_removal_gutters(restored) == {"  2    "}
        stdout, stderr = terminal.finish(b"m")
        assert stdout == base
        assert stderr == b""
        assert terminal.child.returncode == 0


# @proves s-vx1004
# @proves s-vx1101
# @proves s-vx1102
# @proves s-vx1114
# @proves s-vx9501
# {#it-vr3201}
def test_vdiff_starts_at_the_expected_comparison(tmp_path):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_bytes(b"first version\n")
    second.write_bytes(b"second version\n")
    with terminal_for("vdiff", first, second) as terminal:
        frame = terminal.frame()
        assert "┏━ Diff #1 → #2".encode() in frame[1]
        assert paint_contains(frame, "  first version")
        assert paint_contains(frame, "  second version")
        stdout, stderr = terminal.finish(b"q")
        assert stdout == b""
        assert stderr == b""
        assert terminal.child.returncode == 0
    assert first.read_bytes() == b"first version\n"
    assert second.read_bytes() == b"second version\n"

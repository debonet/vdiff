#!/usr/bin/env python3

import curses
import os
import sys
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from itertools import islice, zip_longest
from pathlib import Path
from tempfile import mkstemp

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from merge_document import MergeDocument
from picker_core.comparison import display_text
from picker_core.media import binary_sample, launch_associated
from picker_core.render import line_numbers, wrap_diff
from picker_core.screen import DisplayRow
from picker_core.terminal import press_common, run_command


PAGE_KEYS = (curses.KEY_PPAGE, curses.KEY_NPAGE)
SCROLL_KEYS = (curses.KEY_UP, curses.KEY_DOWN, *PAGE_KEYS)
PREVIOUS_KEYS = (curses.KEY_UP, curses.KEY_LEFT)
NEXT_KEYS = (curses.KEY_DOWN, curses.KEY_RIGHT)
ENTER_KEYS = (10, 13, curses.KEY_ENTER)
MIN_RUN = 5
RUN_LABEL = {"add": "added", "remove": "removed", "context": "shared"}


@dataclass(slots=True)
class _Section:
    start: int
    stop: int
    role: str | None
    expanded: bool = True


def _line_number(n_line, vn_omitted):
    return n_line + 1 - bisect_left(vn_omitted, n_line)


def _range_label(n_start, n_stop, vn_omitted):
    n_first = _line_number(n_start, vn_omitted)
    n_last = _line_number(n_stop - 1, vn_omitted)
    return f"{n_first}-{n_last}"


def _line_role(a_line):
    if a_line.merged is None:
        return "add"
    return "remove" if a_line.change is None else "context"


def _inclusion_mark(s_role):
    return "   " if s_role == "add" else " ✓ "


def _append_section(va_section, n_start, n_stop, s_role):
    if n_stop - n_start < MIN_RUN:
        s_role = None
    if s_role is None and va_section and va_section[-1].role is None:
        va_section[-1].stop = n_stop
    else:
        va_section.append(_Section(n_start, n_stop, s_role))


def _sections(va_line):
    va_section, vn_missing_merged, vn_missing_change = [], [], []
    n_start, s_previous = 0, None
    for n_line, a_line in enumerate(va_line):
        s_role = _line_role(a_line)
        if s_role == "add":
            vn_missing_merged.append(n_line)
        elif s_role == "remove":
            vn_missing_change.append(n_line)
        if s_role != s_previous:
            if n_line:
                _append_section(va_section, n_start, n_line, s_previous)
            n_start, s_previous = n_line, s_role
    if va_line:
        _append_section(va_section, n_start, len(va_line), s_previous)
    return va_section, vn_missing_merged, vn_missing_change


def _fragments(a_line, s_gutter, c_width):
    s_role = _line_role(a_line)
    y_text = a_line.change if a_line.merged is None else a_line.merged
    s_text = display_text(y_text.removesuffix(b"\n"))
    s_accent = s_role if s_role == "context" else f"{s_role}_accent"
    s_mark = _inclusion_mark(s_role)
    vt_part = [(s_mark, s_role)]
    if s_gutter:
        vt_part.append((s_gutter, s_accent))
    s_body_role = "context" if s_role == "remove" else s_role
    vt_part.append(("  " + s_text, s_body_role))
    c_wrap = max(c_width - 1, len(s_mark) + len(s_gutter))
    return list(wrap_diff(vt_part, c_wrap))


def _shift_line(n_line, n_start, c_removed):
    return n_line - min(max(0, n_line - n_start), c_removed)


# @implements s-vr3101
# @implements s-vr3102
# @implements s-vr4201
# @implements s-vr9303
# @implements s-vr4203
# @implements s-vr4204
# @implements s-vr3107
# @implements s-vr3108
# @implements s-vr7801
# @implements s-vr9401
# @implements s-vr9403
# @implements s-vr6503
# @implements s-vr6504
# @implements s-vr6505
# @implements s-vr6506
# @implements s-vr4208
# @implements s-vr4209
# @implements s-vr4210
# @implements s-vr7601
# @implements s-vr9206
# @implements s-vr9101
# @implements s-vr9202
# @implements s-vr9203
# @implements s-vr9205
# @implements s-vr9209
# @implements s-vr7702
# @implements s-vr8901
# @implements s-vr5302
# @implements s-vr5303
# @implements s-vr5401
# @implements s-vr8903
# @implements s-vr8906
# @implements s-vr9301
# @implements s-vd1006
# @tested-by #ut-vm2001
# @tested-by #ut-vmwr01
# @tested-by #ut-vmemp1
# @tested-by #ut-vmcan1
# @tested-by #ut-vr42f1
# @tested-by #ut-vr65g1
# @tested-by #ut-vr65g2
# @tested-by #ut-vr65l1
# @tested-by #ut-vr65l2
# @tested-by #ut-vr42p1
# @tested-by #ut-vr77u1
# @tested-by #ut-vr77u2
# @tested-by #ut-vr42o1
# @tested-by #ut-vr53n1
# @tested-by #ut-vr53n2
# @tested-by #ut-vr53n3
# @tested-by #ut-vr53n4
# @tested-by #ut-vr54t1
# @tested-by #ut-vr89n1
# @tested-by #ut-vr89n2
# @tested-by #ut-vr89c1
# @tested-by #ut-vr93c1
# @tested-by #ut-vr89q1
# @tested-by #ut-vr91f1
# @tested-by #ut-vr92f1
# @tested-by #ut-vr92f2
# #im-77672042
class MergePicker:
    heading = "Merge files"
    capture_ctrl_z = True
    marked = None
    image = None
    scale = -1
    absolute = False
    offset = 0

    def __init__(self, inputs):
        self.inputs = inputs
        self.selected = 1
        self.lower_focus = True
        self.status = ""
        self.action = None
        self.plain_preview = False
        self._b_numbers = True
        self._c_width, self._c_height = 80, 8
        self._c_preview_width, self._c_preview_height = 80, 8
        self._document = MergeDocument(
            inputs[0].contents, inputs[self.selected].contents,
        )
        self._start_comparison()

    @property
    def preview_title(self):
        if self.plain_preview:
            return "preview of merged file"
        s_name = Path(self.inputs[self.selected].label).name.replace("\t", r"\t")
        return f"Merge <- {s_name}"

    def _shortcut_commands(self):
        t_actions = (("m", "merge"), ("ctrl-z", "undo"), ("o", "open"))
        if self.plain_preview:
            return (
                *t_actions, ("p", "comparison"),
                ("↑/↓", "scroll"), ("pgup/pgdn", "page"),
            )
        t_actions = (*t_actions, ("p", "preview"))
        t_numbers = ("#", "line nums")
        if not self.lower_focus:
            return (
                *t_actions, ("↑/←", "previous file"), ("↓/→", "next file"),
                ("tab", "comparison"), t_numbers,
            )
        return (
            *t_actions, t_numbers, ("←/→", "goto section"),
            ("↑/↓", "change lines"), ("enter", "collapse"),
            ("space", "toggle inclusion"), ("pgup/pgdn", "page"),
            ("tab", "files"),
        )

    @staticmethod
    def _format_shortcut_column(t_commands):
        c_keys = max(len(s_key) for s_key, _ in t_commands)
        c_actions = max(len(s_action) for _, s_action in t_commands)
        return tuple(
            f"{s_key:>{c_keys}} - {s_action:<{c_actions}}"
            for s_key, s_action in t_commands
        )

    @staticmethod
    def _join_shortcut_columns(vt_column, s_gap):
        return tuple(
            s_gap.join(t_row).rstrip()
            for t_row in zip_longest(*vt_column, fillvalue="")
        )

    def shortcut_rows(self, c_width, c_rows):
        vt_command = self._shortcut_commands()
        c_limit = min(c_rows, len(vt_command))
        for c_height in range(1, c_limit + 1):
            vt_column = [
                self._format_shortcut_column(vt_command[n:n + c_height])
                for n in range(0, len(vt_command), c_height)
            ]
            for s_gap in ("  ", " "):
                vs_rows = self._join_shortcut_columns(vt_column, s_gap)
                if max(map(len, vs_rows)) <= c_width:
                    return vs_rows

        vt_visible = []
        for t_column in vt_column:
            c_column = len(t_column[0])
            if c_column > c_width:
                break
            vt_visible.append(t_column)
            c_width -= c_column + 1
        return self._join_shortcut_columns(vt_visible, " ")

    def result(self):
        return self._document.result()

    def resize(self, c_width, c_height):
        if self.plain_preview:
            c_width, c_height = max(1, c_width), max(1, c_height)
            if c_width != self._c_preview_width:
                self._t_preview_top = self._t_preview_top[0], 0
            self._c_preview_width = c_width
            self._c_preview_height = c_height
            self._refresh_preview()
            return
        c_width, c_height = max(2, c_width), max(1, c_height)
        if c_width != self._c_width:
            self._reset_comparison_fragments()
        if (c_width, c_height) != (self._c_width, self._c_height):
            self._c_width, self._c_height = c_width, c_height
            self._refresh()

    def _reset_comparison_fragments(self):
        self._t_cursor = self._t_cursor[0], min(self._t_cursor[1], 0)
        self._t_top = self._t_top[0], min(self._t_top[1], 0)

    def _toggle_numbers(self):
        self._b_numbers = not self._b_numbers
        self._reset_comparison_fragments()
        if not self.plain_preview:
            self._refresh()

    def _paint_line(self, n_line):
        a_line = self._document.lines[n_line]
        if not self._b_numbers:
            return _fragments(a_line, "", self._c_width)
        n_merged = (
            _line_number(n_line, self._vn_missing_merged)
            if a_line.merged is not None else None
        )
        n_change = (
            _line_number(n_line, self._vn_missing_change)
            if a_line.change is not None else None
        )
        s_gutter = line_numbers(n_merged, n_change, self._c_number_width)
        return _fragments(a_line, s_gutter, self._c_width)

    def _rebuild_sections(self, at_fold=()):
        va_line = self._document.lines
        self._va_section, self._vn_missing_merged, self._vn_missing_change = (
            _sections(va_line)
        )
        c_largest = len(va_line) - min(
            len(self._vn_missing_merged), len(self._vn_missing_change),
        )
        self._c_number_width = max(2, len(str(c_largest)))
        self._vn_section_start = [a.start for a in self._va_section]
        self._vn_summary_start = [
            a.start for a in self._va_section if a.role is not None
        ]
        for a_section in self._va_section:
            t_key = a_section.start, a_section.stop, a_section.role
            a_section.expanded = t_key not in at_fold
            if a_section.role is not None:
                s_old, s_new = self._summary_ranges(a_section)
                self._c_number_width = max(
                    self._c_number_width, len(s_old), len(s_new),
                )

    def _start_comparison(self):
        self._rebuild_sections()
        self._t_top = (
            0, -1 if self._vn_summary_start
            and self._vn_summary_start[0] == 0 else 0,
        )
        self._t_cursor = (0, 0)
        self._refresh()

    def _section_at(self, n_line):
        return bisect_right(self._vn_section_start, n_line) - 1

    def _summary_ranges(self, a_section):
        s_role = a_section.role
        n_start, n_stop = a_section.start, a_section.stop
        s_old = _range_label(
            n_start, n_stop, self._vn_missing_merged,
        ) if s_role != "add" else ""
        s_new = _range_label(
            n_start, n_stop, self._vn_missing_change,
        ) if s_role != "remove" else ""
        return s_old, s_new

    def _summary(self, n_section, a_section):
        s_role = a_section.role
        c_line = a_section.stop - a_section.start
        vt_part = [
            (" ", "summary_accent"), (_inclusion_mark(s_role), "summary"),
        ]
        if self._b_numbers:
            s_old, s_new = self._summary_ranges(a_section)
            s_gutter = line_numbers(s_old, s_new, self._c_number_width)
            vt_part.append((s_gutter, "summary_accent"))
        vt_part.append((f"  {c_line} {RUN_LABEL[s_role]} lines", "summary"))
        return DisplayRow(vt_part, section=n_section)

    def _walk(self):
        n_top, n_fragment_top = self._t_top
        if not self._va_section:
            return
        n_first = self._section_at(n_top)
        for n_section in range(n_first, len(self._va_section)):
            a_section = self._va_section[n_section]
            if a_section.role is not None and (
                n_section != n_first or n_fragment_top < 0
            ):
                yield (a_section.start, -1), self._summary(
                    n_section, a_section,
                )
            if not a_section.expanded:
                continue
            for n_line in range(max(n_top, a_section.start), a_section.stop):
                n_begin = max(0, n_fragment_top) if n_line == n_top else 0
                va_fragment = self._paint_line(n_line)
                for n_fragment in range(n_begin, len(va_fragment)):
                    yield (n_line, n_fragment), DisplayRow(
                        [(" ", "context"), *va_fragment[n_fragment]],
                        change=n_line,
                    )

    def _page(self):
        self.rows, self._vt_positions, self.active_row = [], [], -1
        for t_position, a_row in islice(self._walk(), self._c_height):
            if t_position == self._t_cursor:
                self.active_row = len(self.rows)
            self._vt_positions.append(t_position)
            self.rows.append(a_row)

    def _adjacent(self, t_row, d_step):
        n_line, n_fragment = t_row
        n_section = self._section_at(n_line)
        a_section = self._va_section[n_section]

        if d_step > 0:
            if n_fragment == -1 and a_section.expanded:
                return n_line, 0
            if n_fragment >= 0:
                if n_fragment + 1 < len(self._paint_line(n_line)):
                    return n_line, n_fragment + 1
                if n_line + 1 < a_section.stop:
                    return n_line + 1, 0
            if n_section + 1 < len(self._va_section):
                a_next = self._va_section[n_section + 1]
                return a_next.start, -1 if a_next.role is not None else 0
            return t_row

        if n_fragment > 0:
            return n_line, n_fragment - 1
        if n_fragment == 0:
            if n_line > a_section.start:
                return n_line - 1, len(self._paint_line(n_line - 1)) - 1
            if a_section.role is not None:
                return n_line, -1
        if n_section == 0:
            return t_row
        a_previous = self._va_section[n_section - 1]
        if a_previous.expanded:
            n_last = a_previous.stop - 1
            return n_last, len(self._paint_line(n_last)) - 1
        return a_previous.start, -1

    def _move(self, t_row, c_step):
        if not self._va_section:
            return t_row
        for _ in range(abs(c_step)):
            t_next = self._adjacent(t_row, c_step)
            if t_next == t_row:
                break
            t_row = t_next
        return t_row

    def _refresh(self):
        self._t_top = min(self._t_top, self._t_cursor)
        self._page()
        if self.rows and self.active_row == -1:
            self._t_top = self._move(self._t_cursor, 1 - self._c_height)
            self._page()

    def _toggle(self):
        if not self._va_section:
            return
        n_start, n_fragment = self._t_cursor
        b_summary = n_fragment < 0
        n_stop = (
            self._va_section[self._section_at(n_start)].stop
            if b_summary else n_start + 1
        )
        c_removed = (
            n_stop - n_start
            if self._document.lines[n_start].change is None else 0
        )
        at_fold = {
            (_shift_line(a.start, n_start, c_removed),
             _shift_line(a.stop, n_start, c_removed), a.role)
            for a in self._va_section
            if not a.expanded
        }
        self._document.toggle_run(n_start, n_stop)
        self._refresh_after_edit(at_fold, n_start, n_fragment, c_removed)

    def _undo(self):
        if not self._document.undo(self.inputs[self.selected].contents):
            self.status = "Nothing to undo"
            return
        at_fold = {
            (a.start, a.stop, a.role) for a in self._va_section if not a.expanded
        }
        n_start, n_fragment = self._t_cursor
        self._refresh_after_edit(at_fold, n_start, n_fragment, 0)

    def _refresh_after_edit(self, at_fold, n_start, n_fragment, c_removed):
        self._rebuild_sections(at_fold)
        if not self._va_section:
            self._t_top = self._t_cursor = (0, 0)
        else:
            self._position_after_toggle(n_start, n_fragment, c_removed)
        if self.plain_preview:
            self._load_preview()
        else:
            self._refresh()

    def _position_after_toggle(self, n_start, n_fragment, c_removed):
        n_target = min(n_start, len(self._document.lines) - 1)
        a_target = self._va_section[self._section_at(n_target)]
        if not a_target.expanded or (
            n_fragment < 0 and a_target.role is not None
            and n_target == a_target.start
        ):
            self._t_cursor = a_target.start, -1
        else:
            self._t_cursor = n_target, self._bounded_fragment(
                n_target, 0 if c_removed else n_fragment,
            )
        n_top, n_top_fragment = self._t_top
        n_top = min(_shift_line(n_top, n_start, c_removed), n_target)
        a_top = self._va_section[self._section_at(n_top)]
        if not a_top.expanded:
            self._t_top = a_top.start, -1
        elif a_top.role is not None and n_top == a_top.start and (
            n_top_fragment <= 0 or self._t_cursor == (n_top, -1)
        ):
            self._t_top = n_top, -1
        else:
            self._t_top = n_top, self._bounded_fragment(n_top, n_top_fragment)

    def _bounded_fragment(self, n_line, n_fragment):
        return max(0, min(n_fragment, len(self._paint_line(n_line)) - 1))

    def click_row(self, n_row):
        if self.plain_preview or not 0 <= n_row < len(self._vt_positions):
            return
        self.lower_focus = True
        self.status = ""
        self._t_cursor = self._vt_positions[n_row]
        self._toggle()

    def _select(self, c_delta):
        n_selected = min(max(0, self.selected + c_delta), len(self.inputs) - 1)
        if n_selected == self.selected:
            return
        self.selected = n_selected
        self._document.compare(self.inputs[self.selected].contents)
        self._start_comparison()

    def _jump_section(self, d_step):
        n_line, n_fragment = self._t_cursor
        if d_step > 0:
            n_summary = bisect_right(self._vn_summary_start, n_line)
        elif n_fragment < 0:
            n_summary = bisect_left(self._vn_summary_start, n_line) - 1
        else:
            n_summary = bisect_right(self._vn_summary_start, n_line) - 1
        if 0 <= n_summary < len(self._vn_summary_start):
            self._t_cursor = self._vn_summary_start[n_summary], -1
            self._refresh()

    def _press_preview(self, z_key):
        if z_key == ord(" "):
            self._toggle()
        elif z_key in ENTER_KEYS and self._va_section and self._t_cursor[1] < 0:
            a_section = self._va_section[self._section_at(self._t_cursor[0])]
            a_section.expanded = not a_section.expanded
            self._refresh()
        elif z_key in SCROLL_KEYS:
            c_step = self._c_height if z_key in PAGE_KEYS else 1
            if z_key in (curses.KEY_UP, curses.KEY_PPAGE):
                c_step = -c_step
            self._t_cursor = self._move(self._t_cursor, c_step)
            self._refresh()
        elif z_key in (curses.KEY_LEFT, curses.KEY_RIGHT):
            self._jump_section(-1 if z_key == curses.KEY_LEFT else 1)

    def _plain_fragments(self, n_line):
        vt_part = [(display_text(self._vy_preview[n_line]), "context")]
        return list(wrap_diff(vt_part, self._c_preview_width))

    def _plain_rows(self):
        n_top, n_fragment_top = self._t_preview_top
        for n_line in range(n_top, len(self._vy_preview)):
            n_begin = n_fragment_top if n_line == n_top else 0
            for vt_part in self._plain_fragments(n_line)[n_begin:]:
                yield DisplayRow(vt_part)

    def _refresh_preview(self):
        self.rows = list(islice(self._plain_rows(), self._c_preview_height))
        self.active_row = -1

    def _scroll_preview(self, z_key):
        if not self._vy_preview or z_key not in SCROLL_KEYS:
            return
        n_line, n_fragment = self._t_preview_top
        c_step = self._c_preview_height if z_key in PAGE_KEYS else 1
        for _ in range(c_step):
            if z_key in (curses.KEY_UP, curses.KEY_PPAGE):
                if n_fragment:
                    n_fragment -= 1
                elif n_line:
                    n_line -= 1
                    n_fragment = len(self._plain_fragments(n_line)) - 1
                else:
                    break
            elif n_fragment + 1 < len(self._plain_fragments(n_line)):
                n_fragment += 1
            elif n_line + 1 < len(self._vy_preview):
                n_line += 1
                n_fragment = 0
            else:
                break
        self._t_preview_top = n_line, n_fragment
        self._refresh_preview()

    def _toggle_preview(self):
        self.plain_preview = not self.plain_preview
        if self.plain_preview:
            self._t_preview_top = (0, 0)
            self._load_preview()
        else:
            self._vy_preview = []
            self._refresh()

    def _load_preview(self):
        *vy_complete, y_last = self.result().split(b"\n")
        self._vy_preview = [y_line.removesuffix(b"\r") for y_line in vy_complete]
        if y_last:
            self._vy_preview.append(y_last)
        if self._vy_preview:
            n_line, n_fragment = self._t_preview_top
            n_line = min(n_line, len(self._vy_preview) - 1)
            n_fragment = min(n_fragment, len(self._plain_fragments(n_line)) - 1)
            self._t_preview_top = n_line, n_fragment
        else:
            self._t_preview_top = (0, 0)
        self._refresh_preview()

    def _open_merge(self):
        try:
            n_descriptor, s_path = mkstemp(
                prefix="vmerge-", suffix=self.inputs[0].path.suffix,
            )
            a_path = Path(s_path)
            try:
                with os.fdopen(n_descriptor, "wb") as f_snapshot:
                    f_snapshot.write(self.result())
                launch_associated(a_path)
            except BaseException:
                a_path.unlink(missing_ok=True)
                raise
        except OSError as x_error:
            self.status = str(x_error)

    def press(self, z_key):
        self.status = ""
        if z_key in (ord("q"), 27):
            self.action = "cancel"
        elif z_key == ord("m"):
            self.action = "save"
        elif z_key == ord("o"):
            self._open_merge()
        elif z_key == ord("p"):
            self._toggle_preview()
        elif z_key in (ord("u"), 26):
            self._undo()
        elif z_key == ord("#"):
            self._toggle_numbers()
        elif self.plain_preview:
            self._scroll_preview(z_key)
        elif press_common(self, z_key):
            return
        elif self.lower_focus:
            self._press_preview(z_key)
        elif z_key in PREVIOUS_KEYS:
            self._select(-1)
        elif z_key in NEXT_KEYS:
            self._select(1)


# @implements s-vm1108
# @tested-by #ut-vmvl01
# #im-de61a66d
def _merge_picker(inputs):
    for item in inputs:
        try:
            y_content = item.contents
        except ValueError as error:
            raise ValueError(f"{item.label}: {error}") from None
        if binary_sample(y_content, final=True):
            raise ValueError(f"{item.label}: merge requires UTF-8 text files.")
    return MergePicker(inputs)


# @implements s-vd1005
# @implements s-vd1006
# @implements s-vr4208
# @tested-by #ut-vm2003
# #im-2377f231
def _finish(view):
    if view.action != "save":
        return 1
    sys.stdout.buffer.write(view.result())
    sys.stdout.buffer.flush()
    return 0


def main(arguments):
    return run_command(
        "vmerge", arguments, "Interactively merge text files",
        _merge_picker, _finish,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

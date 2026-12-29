#!/usr/bin/env python3

import curses
import sys
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from picker_core.comparison import Row, Section, TextComparison, display_text
from picker_core.media import ImageComparison, binary_sizes
from picker_core.render import format_diff
from picker_core.screen import DisplayRow, wrap_row
from picker_core.terminal import press_common, press_image, run_command


ENTER = (10, 13, curses.KEY_ENTER)
UP_DOWN = (curses.KEY_UP, curses.KEY_DOWN)
LEFT_RIGHT = (curses.KEY_LEFT, curses.KEY_RIGHT)
PAGE = (curses.KEY_PPAGE, curses.KEY_NPAGE)
FORWARD = (curses.KEY_DOWN, curses.KEY_RIGHT, curses.KEY_NPAGE)


@dataclass
class Preview:
    sections: list[Section]
    digits: int = 2
    image: ImageComparison | None = None


def fa_message_preview(vs_line):
    va_row = [Row("context", None, None, s_line, None) for s_line in vs_line]
    return Preview([Section(None, va_row)])


# @implements s-vx1106
# @implements s-vx9501
# @tested-by #ut-vd2005
# @tested-by #ut-vd95s1
# #im-6804ed4f
def compare_files(a_reference, a_focused):
    try:
        a_focus = a_focused.media
        if a_reference is a_focused:
            if a_focus.image:
                return Preview([], image=ImageComparison(a_focus.image))
            if a_focus.binary:
                return fa_message_preview(binary_sizes(a_focus.size))
            y_text = a_focused.contents
            if not y_text:
                return fa_message_preview(["Empty file"])
            vy_line = y_text.removesuffix(b"\n").split(b"\n")
            return fa_message_preview(map(display_text, vy_line))

        a_base = a_reference.media
        if a_focus.image:
            return Preview(
                [], image=ImageComparison(a_focus.image, a_base.image)
            )
        if a_focus.binary or a_base.binary:
            return fa_message_preview(binary_sizes(a_focus.size, a_base.size))
        return TextComparison(a_reference.contents, a_focused.contents)
    except (OSError, ValueError) as x_error:
        return fa_message_preview([str(x_error)])


def fva_layout(a_comparison, c_width):
    va_display_row = []
    c_digit = a_comparison.digits
    for n_section, a_section in enumerate(a_comparison.sections):
        if a_section.title is not None:
            s_fold = "▼" if a_section.expanded else "▶"
            vt_part = [
                (f" {s_fold} ".ljust(2 * c_digit + 3), "hunk_accent"),
                ("  " + a_section.title, "hunk"),
            ]
            va_display_row.append(DisplayRow(vt_part, section=n_section))
        if not a_section.expanded:
            continue
        va_row = list(a_section.rows)
        vt_row = [
            (a_row.kind, a_row.old, a_row.new, a_row.text)
            for a_row in va_row
        ]
        for a_row, vt_part in zip(va_row, format_diff(vt_row, c_digit)):
            if a_row.old is None and a_row.new is None:
                vt_part = [(a_row.text, "context")]
            va_display_row.extend(wrap_row(DisplayRow(vt_part), c_width))
    return va_display_row or [DisplayRow([("", "context")])]


def fn_bounded(n_value, c_value):
    return min(max(0, c_value - 1), max(0, n_value))


# @implements s-vx1101
# @implements s-vx1102
# @implements s-vx1104
# @implements s-vx1108
# @implements s-vx1109
# @implements s-vx1114
# @tested-by #ut-vd2002
# @tested-by #ut-vd2003
# #im-f436f4ef
class DiffPicker:
    heading = "Compare files"

    def __init__(self, va_input):
        self.inputs = va_input
        self.marked = 0
        self.selected = 1
        self.lower_focus = len(va_input) == 2
        self.action = None
        self.status = ""
        self.width, self.height = 80, 8
        self.scale, self.absolute = -1, False
        self.compare()

    @property
    def image(self):
        return getattr(self.comparison, "image", None)

    @property
    def preview_title(self):
        a_image = self.image
        if a_image:
            if a_image.marked is not None:
                s_mode = "b" if self.absolute else "a"
                return f"Image diff {s_mode} · scale {2 ** self.scale:g}"
            a_raster = a_image.focused
            c_width, c_height = (
                a_raster.original_width, a_raster.original_height,
            )
            return f"Image · {c_width} × {c_height}"
        if self.selected == self.marked:
            return f"File #{self.selected + 1} (marked)"
        return f"Diff #{self.marked + 1} → #{self.selected + 1}"

    @property
    def active_row(self):
        return self.headers[self.active] if self.headers else -1

    @property
    def footer(self):
        if not self.lower_focus:
            return (
                "Tab preview  ↑/← previous  ↓/→ next  Space mark",
                "Enter close  q close",
            )
        a_image = self.image
        if a_image is not None:
            s_keys = "  ↑/↓ scale  ←/→ mode" if a_image.marked else ""
            return "Tab files" + s_keys, "q close"
        return (
            "Tab files  ↑/↓ scroll  ←/→ section  Space/Enter fold",
            "q close",
        )

    def compare(self):
        self.comparison = compare_files(
            self.inputs[self.marked], self.inputs[self.selected],
        )
        self.offset = self.active = 0
        self.relayout()

    def relayout(self):
        self.rows = fva_layout(self.comparison, self.width)
        self.headers = [
            n_row for n_row, a_row in enumerate(self.rows)
            if a_row.section is not None
        ]

    def resize(self, c_width, c_height):
        if c_width != self.width:
            self.width = c_width
            self.relayout()
        self.height = max(1, c_height)
        self.offset = self.clamped_offset(self.offset)

    def clamped_offset(self, n_offset):
        return fn_bounded(n_offset, len(self.rows) - self.height + 1)

    def press(self, z_key):
        self.status = ""
        if z_key in (ord("q"), 27):
            self.action = "close"
        elif not press_common(self, z_key):
            if not self.lower_focus:
                self.press_list(z_key)
            elif self.image is not None:
                press_image(self, z_key)
            else:
                self.press_preview(z_key)

    def press_list(self, z_key):
        if z_key in (*UP_DOWN, *LEFT_RIGHT):
            d_step = 1 if z_key in FORWARD else -1
            n_selected = fn_bounded(self.selected + d_step, len(self.inputs))
            if self.selected != n_selected:
                self.selected = n_selected
                self.compare()
        elif z_key in (ord(" "), ord("m")):
            self.marked = self.selected
            self.compare()
        elif z_key in ENTER:
            self.action = "close"

    def press_preview(self, z_key):
        if z_key in (*UP_DOWN, *PAGE):
            d_step = self.height if z_key in PAGE else 1
            d_step = d_step if z_key in FORWARD else -d_step
            self.offset = self.clamped_offset(self.offset + d_step)
            self.active = max(0, bisect_right(self.headers, self.offset) - 1)
        elif z_key in LEFT_RIGHT and self.headers:
            d_step = 1 if z_key == curses.KEY_RIGHT else -1
            self.active = fn_bounded(self.active + d_step, len(self.headers))
            self.offset = self.active_row
        elif z_key in (*ENTER, ord(" ")) and self.headers:
            self.offset = self.active_row
            n_section = self.rows[self.offset].section
            a_section = self.comparison.sections[n_section]
            a_section.expanded = not a_section.expanded
            self.relayout()
            self.resize(self.width, self.height)


# @implements s-vx1004
# @tested-by #ut-vd2004
# #im-ed3aacf2
def main(vs_argument):
    return run_command(
        "vdiff", vs_argument, "Compare files", DiffPicker, lambda _: 0,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

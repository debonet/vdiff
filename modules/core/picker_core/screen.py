import curses
import textwrap
from dataclasses import dataclass, replace

from .render import (
    DARK_DIFF_RGB, LIGHT_DIFF_RGB, dark_terminal, diff_cells, draw_image,
    fit_cells, paint_rgb, picker_colors, rgb_cell_output, text_width,
    truncate_cells, truecolor_terminal, wrap_diff,
)


@dataclass
class DisplayRow:
    parts: list
    section: int | None = None
    change: int | None = None


# @implements s-vc3004
# @tested-by #ut-vc3114
# #im-d899c427
def wrap_row(row: DisplayRow, width: int):
    for parts in wrap_diff(row.parts, width):
        yield replace(row, parts=parts)


# @------
def file_label(label, width):
    if text_width(label) <= width:
        return label
    parent, separator, name = label.rpartition("/")
    remaining = width - text_width(name) - 1
    if separator and remaining > 1:
        return truncate_cells(parent, remaining) + separator + name
    return truncate_cells(name if separator else label, width)


class Screen:
    def __init__(self, screen):
        self.screen = screen
        self.truecolor = truecolor_terminal()
        dark = dark_terminal(screen, self.truecolor)
        self.colors = picker_colors(dark)
        self.palette = DARK_DIFF_RGB if dark else LIGHT_DIFF_RGB
        self.output = []
        self.raster_key = self.raster = None

    def line(self, row, text, width, column=1, style=0):
        if width > 0:
            self.screen.addstr(row, column, fit_cells(text.expandtabs(4), width),
                               style)

    def frame(self, top, bottom, title, focused):
        corners = "┏┓┗┛━┃" if focused else "┌┐└┘─│"
        tl, tr, bl, br, horizontal, vertical = corners
        style = curses.A_BOLD if focused else curses.A_DIM
        label = f"{horizontal} {truncate_cells(title, self.inside - 4)} "
        rule = horizontal * (self.inside - text_width(label))
        self.screen.addstr(top, 0, f"{tl}{label}{rule}{tr}", style)
        for row in range(top + 1, bottom):
            self.screen.addstr(row, 0, vertical, style)
            self.screen.addstr(row, self.inside + 1, vertical, style)
        self.screen.addstr(
            bottom, 0, f"{bl}{horizontal * self.inside}{br}", style,
        )

    def file_list(self, view, height):
        capacity = min(len(view.inputs), max(1, (height - 9) // 2))
        start = min(len(view.inputs) - capacity,
                    max(0, view.selected - capacity // 2))
        selected_row = 2 + view.selected - start
        visible = view.inputs[start:start + capacity]
        label_width = max(text_width(item.label) for item in visible) + 5
        details = view.inputs[view.selected].details
        details_width = max(map(text_width, details), default=0)
        beside = label_width + details_width + 4 <= self.inside
        if beside:
            detail_row = max(2, selected_row - len(details) // 2)
            detail_column = self.inside - details_width - 1
        else:
            detail_row = 2 + capacity
            detail_column = 3
            details = [
                part for detail in details
                for part in textwrap.wrap(detail, self.inside - detail_column + 1)
            ][:max(0, height - capacity - 8)]
        bottom = max(2 + capacity, detail_row + len(details))
        self.frame(1, bottom, "Files", not (
            view.lower_focus or getattr(view, "plain_preview", False)
        ))
        for index, item in enumerate(visible, start):
            selected = index == view.selected
            marked = index == view.marked
            color = "selected" if selected else "marked" if marked else "context"
            arrow = "━━▶ " if marked else "    "
            limit = detail_column - 1 if beside and not selected else self.inside
            row = 2 + index - start
            self.line(row, arrow + file_label(item.label, limit - 4), limit,
                      style=self.colors[color])
            if selected and marked:
                self.line(row, arrow, 4, style=self.colors["marked"])
        highlight = self.colors["selected"]
        if not beside and details:
            for row in range(selected_row + 1, detail_row):
                self.line(row, " ", 1, column=detail_column, style=highlight)
        for row, detail in enumerate(details, start=detail_row):
            limit = (self.inside - detail_column + 1 if not beside
                     else details_width + 2)
            self.line(row, " " + detail, limit, detail_column, highlight)
        return bottom

    def draw_text(self, view, top, visible_rows):
        end = view.offset + visible_rows
        active = view.active_row
        rn_row = range(view.offset, min(end, len(view.rows)))
        self._t_mouse_rows = top, rn_row
        for index in rn_row:
            row = view.rows[index]
            y = top + index - view.offset
            parts = row.parts
            if view.lower_focus and index == active:
                label, role = parts[0]
                parts = [("›" + label[1:], role), *parts[1:]]
            for column, text, role in diff_cells(parts, self.inside):
                style = self.colors.get(role, self.colors.get(
                    role.removesuffix("_accent"), 0,
                ))
                self.screen.addstr(y, column + 1, text, style)
                if self.truecolor and role in self.palette:
                    self.output.append(rgb_cell_output(
                        y, column + 1, text, self.palette[role],
                    ))

    def click(self, f_click_row, f_press):
        try:
            _, n_x, n_y, _, z_button = curses.getmouse()
        except curses.error:
            return
        if not z_button & curses.BUTTON1_PRESSED:
            return
        if self._t_mouse_button is not None:
            n_row, rn_column, z_key = self._t_mouse_button
            if n_y == n_row and n_x in rn_column:
                f_press(z_key)
                return
        if not callable(f_click_row) or self._t_mouse_rows is None:
            return
        n_top, rn_row = self._t_mouse_rows
        n_visible = n_y - n_top
        if 1 <= n_x <= self.inside and 0 <= n_visible < len(rn_row):
            f_click_row(rn_row[n_visible])

    def draw_preview(self, view, top, bottom):
        b_plain = getattr(view, "plain_preview", False)
        self.frame(top, bottom, view.preview_title, view.lower_focus or b_plain)
        visible_rows = bottom - top - 1
        view.resize(self.inside, visible_rows)
        if b_plain:
            self.plain(view, top + 1, visible_rows)
        elif view.image is None:
            self.draw_text(view, top + 1, visible_rows)
        elif visible_rows > 0:
            key = (view.image, self.inside, visible_rows,
                   view.scale, view.absolute)
            if key != self.raster_key:
                self.raster = view.image.pixels(
                    self.inside, 2 * visible_rows, 2 ** view.scale, view.absolute,
                )
                self.raster_key = key
            draw_image(self.screen, self.raster, top + 1, visible_rows,
                       self.inside, self.output if self.truecolor else None)

    def footer(self, view, height, vs_shortcut, c_action):
        s_action = ""
        if vs_shortcut is None:
            keys, action = view.footer
            vs_shortcut = (keys,)
            s_action = f"o open  {action}"
        n_start = height - c_action - len(vs_shortcut)
        for n_row, s_shortcut in enumerate(vs_shortcut, n_start):
            self.line(n_row, s_shortcut, self.inside)
        if not c_action:
            return
        n_row = height - 1
        c_message = self.inside
        t_button = getattr(view, "footer_button", None)
        if t_button is not None:
            s_label, z_key = t_button
            c_label = text_width(s_label)
            if 0 < c_label <= self.inside:
                n_button = self.inside - c_label + 1
                c_message = n_button - 2
                self.line(n_row, s_label, c_label, column=n_button,
                          style=self.colors["selected"])
                self._t_mouse_button = (
                    n_row, range(n_button, n_button + c_label), z_key,
                )
        self.line(n_row, view.status or s_action, c_message)

    # @implements s-vc7601
    # @tested-by #ut-vc4203
    # #im-84a594bb
    def plain(self, view, n_top, c_height):
        n_offset = getattr(view, "offset", 0)
        for n_row, a_row in enumerate(
            view.rows[n_offset:n_offset + c_height], start=n_top,
        ):
            s_text = "".join(s_part for s_part, _ in a_row.parts)
            self.line(n_row, s_text, self.inside)

    # @implements s-vx1103
    # @implements s-vx1105
    # @implements s-vx1107
    # @implements s-vc9101
    # @implements s-vc9207
    # @tested-by #ut-vd2008
    # @tested-by #ut-vc91f1
    # #im-babbe80e
    def draw(self, view):
        height, width = self.screen.getmaxyx()
        self.inside = width - 3
        self._t_mouse_rows = None
        self._t_mouse_button = None
        b_overlay = bool(self.output)
        self.output.clear()
        self.screen.erase()
        if b_overlay and getattr(view, "plain_preview", False):
            self.screen.clearok(True)
        if height < 12 or width < 40:
            self.line(0, "Resize terminal to at least 40 × 12, or press q.",
                      max(0, width - 1), column=0)
        else:
            self.line(0, view.heading, width - 1, column=0, style=curses.A_BOLD)
            bottom = self.file_list(view, height)
            f_shortcuts = getattr(view, "shortcut_rows", None)
            c_action = int(f_shortcuts is None or bool(
                view.status or getattr(view, "footer_button", None)
            ))
            vs_shortcut = None
            if f_shortcuts is not None:
                c_available = max(1, height - bottom - 4 - c_action)
                vs_shortcut = f_shortcuts(self.inside, c_available)
            c_shortcut = 1 if vs_shortcut is None else len(vs_shortcut)
            n_preview_bottom = height - 1 - c_shortcut - c_action
            self.draw_preview(view, bottom + 1, n_preview_bottom)
            self.footer(view, height, vs_shortcut, c_action)
        self.screen.refresh()
        if self.output:
            paint_rgb(self.output)


# @implements s-vc7705
# @implements s-vc7704
# @tested-by #ut-vc65m1
# @tested-by #ut-vc77b1
# #im-c26ad9b4
def run_screen(screen, view):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    painter = Screen(screen)
    f_click_row = getattr(view, "click_row", None)
    z_previous_mask = None
    if callable(f_click_row) or getattr(view, "footer_button", None) is not None:
        _, z_previous_mask = curses.mousemask(curses.BUTTON1_PRESSED)
    try:
        while view.action is None:
            painter.draw(view)
            z_key = screen.getch()
            if z_previous_mask is not None and z_key == curses.KEY_MOUSE:
                painter.click(f_click_row, view.press)
            else:
                view.press(z_key)
    finally:
        if z_previous_mask is not None:
            curses.mousemask(z_previous_mask)

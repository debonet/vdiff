import curses
import difflib
import math
import os
import re
import sys
import time
import unicodedata
from itertools import groupby


# @implements s-vx1107
# @implements s-vc9404
# @tested-by #ut-vr1003
# @tested-by #ut-vc9404
# #im-d81d3dcc
LIGHT_DIFF_RGB = {
    "remove": ((32, 35, 40), (252, 236, 234)),
    "remove_accent": ((32, 35, 40), (247, 208, 204)),
    "add": ((32, 35, 40), (224, 250, 227)),
    "add_accent": ((32, 35, 40), (186, 236, 191)),
    "hunk": ((91, 99, 109), (225, 243, 254)),
    "hunk_accent": ((91, 99, 109), (191, 226, 252)),
    "summary": ((255, 255, 255), (23, 72, 122)),
    "summary_accent": ((255, 255, 255), (16, 55, 98)),
}
DARK_DIFF_RGB = {
    "remove": ((255, 224, 229), (81, 34, 50)),
    "remove_accent": ((255, 224, 229), (143, 48, 68)),
    "add": ((219, 255, 229), (21, 61, 36)),
    "add_accent": ((219, 255, 229), (36, 107, 60)),
    "hunk": ((197, 230, 255), (24, 57, 83)),
    "hunk_accent": ((197, 230, 255), (42, 91, 131)),
    "summary": ((14, 24, 36), (107, 194, 255)),
    "summary_accent": ((14, 24, 36), (69, 163, 230)),
}
DIFF_TOKEN = re.compile(r"\w+|\s+|[^\w\s]")


def _changed_spans(s_before, s_after):
    vv_match = [
        list(DIFF_TOKEN.finditer(s_text)) for s_text in (s_before, s_after)
    ]
    if max(map(len, vv_match)) > 512:
        return (), ()
    x_match = difflib.SequenceMatcher(
        None, *(tuple(x_word[0] for x_word in v_match) for v_match in vv_match)
    )
    if x_match.ratio() < 0.5:
        return (), ()
    vt_left, vt_right = [], []
    v_old, v_new = vv_match
    for s_kind, n_old, n_old_end, n_new, n_new_end in x_match.get_opcodes():
        if s_kind == "equal":
            continue
        if n_old < n_old_end:
            vt_left.append((v_old[n_old].start(), v_old[n_old_end - 1].end()))
        if n_new < n_new_end:
            vt_right.append((v_new[n_new].start(), v_new[n_new_end - 1].end()))
    return vt_left, vt_right


def _diff_accents(vt_row):
    a_span = {}
    v_group = groupby(
        enumerate(vt_row), key=lambda t: t[1][0] in ("add", "remove")
    )
    for b_changed, it_row in v_group:
        if not b_changed:
            continue
        vt_changed = list(it_row)
        vt_removed = [
            (n, s_text) for n, (s_kind, _, _, s_text) in vt_changed
            if s_kind == "remove"
        ]
        vt_added = [
            (n, s_text) for n, (s_kind, _, _, s_text) in vt_changed
            if s_kind == "add"
        ]
        for (n_old, s_before), (n_new, s_after) in zip(vt_removed, vt_added):
            a_span[n_old], a_span[n_new] = _changed_spans(s_before, s_after)
    return a_span


def line_numbers(n_old, n_new, c_digit):
    return f" {n_old or '':>{c_digit}} {n_new or '':>{c_digit}} "


def format_diff(vt_row, c_digit):
    a_span = _diff_accents(vt_row)
    for n, (s_kind, n_old, n_new, s_text) in enumerate(vt_row):
        vt_part = []
        s_accent = f"{s_kind}_accent" if s_kind != "context" else s_kind
        if n_old is not None or n_new is not None:
            vt_part.append((line_numbers(n_old, n_new, c_digit), s_accent))
        vt_part.append(("  ", s_kind))
        n_start = 0
        for n_left, n_right in a_span.get(n, ()):
            vt_part.append((s_text[n_start:n_left], s_kind))
            vt_part.append((s_text[n_left:n_right], s_accent))
            n_start = n_right
        vt_part.append((s_text[n_start:], s_kind))
        yield vt_part


# @implements s-vx1105
# @implements s-vc9404
# @tested-by #ut-vr1001
# @tested-by #ut-vr1002
# #im-00130967
def picker_colors(b_dark):
    a_style = {
        "selected": curses.A_REVERSE,
        "marked": curses.A_BOLD,
        "context": 0,
        "add": curses.A_BOLD,
        "remove": curses.A_BOLD,
        "hunk": curses.A_DIM,
        "summary": curses.A_REVERSE,
        "summary_accent": curses.A_REVERSE,
    }
    if not curses.has_colors() or curses.COLORS < 8 or curses.COLOR_PAIRS < 6:
        return a_style
    if curses.COLORS >= 256:
        if b_dark:
            vt_palette = ((0, 24), (194, 22), (224, 52), (153, 17))
            vt_accent = ((194, 29), (224, 88), (153, 24))
            t_summary, t_summary_accent = (0, 75), (0, 68)
        else:
            vt_palette = ((0, 24), (0, 157), (0, 224), (0, 153))
            vt_accent = ((0, 151), (0, 217), (0, 117))
            t_summary, t_summary_accent = (15, 25), (15, 24)
        n_summary = 9
        z_marked = 130
    else:
        z_text = curses.COLOR_WHITE if b_dark else curses.COLOR_BLACK
        vt_palette = (
            (curses.COLOR_BLACK, curses.COLOR_BLUE),
            (z_text, curses.COLOR_GREEN),
            (z_text, curses.COLOR_MAGENTA),
            (z_text, curses.COLOR_CYAN),
        )
        vt_accent = ()
        t_summary = ((curses.COLOR_BLACK, curses.COLOR_CYAN) if b_dark
                     else (curses.COLOR_WHITE, curses.COLOR_BLUE))
        t_summary_accent = None
        n_summary = 6
        z_marked = curses.COLOR_YELLOW
    vs_role = ("selected", "add", "remove", "hunk")
    for n, (s_role, t_pair) in enumerate(zip(vs_role, vt_palette), 1):
        curses.init_pair(n, *t_pair)
        a_style[s_role] = curses.color_pair(n)
    try:
        curses.use_default_colors()
        curses.init_pair(5, z_marked, -1)
        a_style["marked"] = curses.color_pair(5) | curses.A_BOLD
    except curses.error:
        pass
    if curses.COLOR_PAIRS >= 9:
        for n, (s_role, t_pair) in enumerate(zip(vs_role[1:], vt_accent), 6):
            curses.init_pair(n, *t_pair)
            a_style[f"{s_role}_accent"] = curses.color_pair(n)
    if n_summary < curses.COLOR_PAIRS:
        curses.init_pair(n_summary, *t_summary)
        a_style["summary"] = curses.color_pair(n_summary)
        a_style["summary_accent"] = a_style["summary"]
    if t_summary_accent is not None and n_summary + 1 < curses.COLOR_PAIRS:
        curses.init_pair(n_summary + 1, *t_summary_accent)
        a_style["summary_accent"] = curses.color_pair(n_summary + 1)
    return a_style


# @implements s-vc3004
# @tested-by #ut-vr1004
# @tested-by #ut-vr1005
# #im-bb079919
def _cell_width(ch):
    if unicodedata.category(ch) in ("Mn", "Me"):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def clip_cells(s_text, c_width):
    c_used = 0
    for n, ch in enumerate(s_text):
        c_cell = _cell_width(ch)
        if c_used + c_cell > c_width:
            return s_text[:n], c_used
        c_used += c_cell
    return s_text, c_used


def fit_cells(s_text, c_width):
    s_visible, c_used = clip_cells(s_text, c_width)
    return s_visible + " " * (c_width - c_used)


def text_width(s_text):
    return sum(map(_cell_width, s_text))


def truncate_cells(s_text, c_width):
    s_visible, _ = clip_cells(s_text, c_width)
    if s_visible == s_text or c_width <= 0:
        return s_visible
    s_visible, _ = clip_cells(s_text, c_width - 1)
    return s_visible + "…"


def wrap_diff(vt_part, c_width):
    if sum(len(s_text) for s_text, _ in vt_part) <= c_width and all(
        s_text.isascii() and "\t" not in s_text for s_text, _ in vt_part
    ):
        yield vt_part
        return

    vt_row, c_used = [], 0
    for s_text, s_role in vt_part:
        vch_fragment = []
        for ch in s_text:
            s_chars = " " * (4 - c_used % 4) if ch == "\t" else ch
            for ch_rendered in s_chars:
                c_cell = _cell_width(ch_rendered)
                if c_used + c_cell > c_width and c_used:
                    if vch_fragment:
                        vt_row.append(("".join(vch_fragment), s_role))
                    vt_row.append(("", vt_part[-1][1]))
                    yield vt_row
                    vt_row, vch_fragment, c_used = [], [], 0
                vch_fragment.append(ch_rendered)
                c_used += c_cell
        if vch_fragment:
            vt_row.append(("".join(vch_fragment), s_role))
    vt_row.append(("", vt_part[-1][1]))
    yield vt_row


def diff_cells(vt_part, c_width):
    n_column = 0
    for s_text, s_role in vt_part:
        n_tab_start = n_column % 4
        s_expanded = (" " * n_tab_start + s_text).expandtabs(4)[n_tab_start:]
        s_visible, c_cell = clip_cells(s_expanded, c_width - n_column)
        if s_visible:
            yield n_column, s_visible, s_role
        n_column += c_cell
        if n_column == c_width or s_visible != s_expanded:
            break
    if n_column < c_width:
        yield n_column, " " * (c_width - n_column), vt_part[-1][1]


# @implements s-vx1105
# @tested-by #ut-vr1006
# @tested-by #ut-vr1007
# #im-7cd8b3e6
OSC_BACKGROUND = re.compile(
    r"\x1b\]11;rgb:([\da-f]{1,4})/([\da-f]{1,4})/([\da-f]{1,4})(?:\x07|\x1b\\)",
    re.I,
)


def truecolor_terminal():
    return (
        os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit")
        or "ghostty" in os.environ.get("TERM", "").lower()
        or os.environ.get("TERM_PROGRAM", "").lower() == "ghostty"
        or curses.tigetflag("RGB") == 1
    )


def _query_dark_background(x_screen):
    vz_key = []
    s_reply = ""
    c_delay = curses.get_escdelay()
    curses.set_escdelay(20)
    try:
        sys.stdout.write("\x1b]11;?\x1b\\")
        sys.stdout.flush()
        r_deadline = time.monotonic() + 0.15
        while len(vz_key) < 64:
            r_remaining = r_deadline - time.monotonic()
            if r_remaining <= 0:
                break
            x_screen.timeout(max(1, math.ceil(r_remaining * 1000)))
            z_key = x_screen.getch()
            if z_key == -1:
                break
            vz_key.append(z_key)
            s_reply += chr(z_key) if 0 <= z_key <= 127 else "\ufffd"
            x_match = OSC_BACKGROUND.search(s_reply)
            if x_match:
                del vz_key[x_match.start():x_match.end()]
                r_red, r_green, r_blue = (
                    int(s, 16) / (16 ** len(s) - 1) for s in x_match.groups()
                )
                return 0.2126 * r_red + 0.7152 * r_green + 0.0722 * r_blue < 0.5
        if "\x1b]11;" in s_reply:
            del vz_key[s_reply.index("\x1b]11;"):]
    finally:
        x_screen.timeout(-1)
        curses.set_escdelay(c_delay)
        for z_key in reversed(vz_key):
            curses.ungetch(z_key)
    return None


def dark_terminal(x_screen, b_truecolor):
    b_reported = _query_dark_background(x_screen) if b_truecolor else None
    if b_reported is not None:
        return b_reported
    vs_field = os.environ.get("COLORFGBG", "").split(";")
    return len(vs_field) > 1 and vs_field[-1] in (
        "0", "1", "2", "4", "5", "8", "9", "12", "13",
    )


# @implements s-vx1112
# @tested-by #ut-vr1008
# #im-78c39fa5
def rgb_cell_output(n_row, n_column, s_text, tt_color):
    t_foreground, t_background = tt_color
    s_fg = ";".join(map(str, t_foreground))
    s_bg = ";".join(map(str, t_background))
    return (
        f"\x1b[{n_row + 1};{n_column + 1}H"
        f"\x1b[38;2;{s_fg};48;2;{s_bg}m{s_text}"
    )


def paint_rgb(vs_output):
    if vs_output:
        sys.stdout.write("\x1b7" + "".join(vs_output) + "\x1b[0m\x1b8")
        sys.stdout.flush()


def draw_image(x_screen, t_raster, n_top, c_row, c_width, vs_rgb):
    c_raster_width, c_raster_height, vy_pixel = t_raster
    c_raster_row = (c_raster_height + 1) // 2
    n_top += (c_row - c_raster_row) // 2
    n_left = 1 + (c_width - c_raster_width) // 2
    c_pitch = c_raster_width * 3
    s_shade = " .:-=+*#%@"
    for n_row in range(c_raster_row):
        n_start = n_row * c_pitch * 2
        vy_upper = vy_pixel[n_start:n_start + c_pitch]
        vy_lower = vy_pixel[n_start + c_pitch:n_start + 2 * c_pitch]
        vy_lower = vy_lower or bytes(c_pitch)
        vtt_pair = [
            (tuple(vy_upper[n:n + 3]), tuple(vy_lower[n:n + 3]))
            for n in range(0, c_pitch, 3)
        ]
        s_text = "".join(
            s_shade[(sum(t_above) + sum(t_below)) * (len(s_shade) - 1) // 1530]
            for t_above, t_below in vtt_pair
        )
        x_screen.addstr(n_top + n_row, n_left, s_text)
        if vs_rgb is not None:
            n_column = n_left
            for tt_color, it_run in groupby(vtt_pair):
                c_run = sum(1 for _ in it_run)
                vs_rgb.append(
                    rgb_cell_output(
                        n_top + n_row, n_column, "▀" * c_run, tt_color,
                    )
                )
                n_column += c_run

from types import SimpleNamespace

import pytest

from picker_core import render


# @proves s-vx1105
# @proves s-vc9404
@pytest.mark.parametrize(
    "c_color,b_dark,z_marked,t_selected,t_removed,t_summary,t_summary_accent",
    [
        (8, False, 3, (0, 4), (0, 5), (7, 4), (7, 4)),
        (8, True, 3, (0, 4), (7, 5), (0, 6), (0, 6)),
        (256, False, 130, (0, 24), (0, 224), (15, 25), (15, 24)),
        (256, True, 130, (0, 24), (224, 52), (0, 75), (0, 68)),
    ],
)
def test_palette(  # {#ut-vr1001}
    monkeypatch, c_color, b_dark, z_marked, t_selected, t_removed,
    t_summary, t_summary_accent,
):
    at_pair = {}
    monkeypatch.setattr(render.curses, "COLORS", c_color, raising=False)
    monkeypatch.setattr(render.curses, "COLOR_PAIRS", 12, raising=False)
    monkeypatch.setattr(render.curses, "has_colors", lambda: True)
    monkeypatch.setattr(render.curses, "use_default_colors", lambda: None)
    monkeypatch.setattr(render.curses, "color_pair", lambda n: n << 8)
    monkeypatch.setattr(
        render.curses, "init_pair",
        lambda n, z_fg, z_bg: at_pair.update({n: (z_fg, z_bg)}),
    )

    a_style = render.picker_colors(b_dark)

    assert a_style["selected"] == 1 << 8
    assert a_style["marked"] == (5 << 8) | render.curses.A_BOLD
    assert at_pair[1] == t_selected
    assert at_pair[3] == t_removed
    assert at_pair[5] == (z_marked, -1)
    assert at_pair[a_style["summary"] >> 8] == t_summary
    assert at_pair[a_style["summary_accent"] >> 8] == t_summary_accent


# @proves s-vx1105
# @proves s-vc9404
def test_palette_in_monochrome(monkeypatch):  # {#ut-vr1002}
    monkeypatch.setattr(render.curses, "has_colors", lambda: False)
    a_style = render.picker_colors(False)
    assert a_style["selected"] == render.curses.A_REVERSE
    assert a_style["marked"] == render.curses.A_BOLD
    assert a_style["summary"] == render.curses.A_REVERSE
    assert a_style["summary_accent"] == a_style["summary"]


# @proves s-vc9404
@pytest.mark.parametrize("a_palette,t_fg,t_bg,t_bg_accent", [
    (render.DARK_DIFF_RGB, (14, 24, 36), (107, 194, 255), (69, 163, 230)),
    (render.LIGHT_DIFF_RGB, (255, 255, 255), (23, 72, 122), (16, 55, 98)),
])
def test_summary_truecolor_palette(  # {#ut-vc9404}
    a_palette, t_fg, t_bg, t_bg_accent,
):
    assert a_palette["summary"] == (t_fg, t_bg)
    assert a_palette["summary_accent"] == (t_fg, t_bg_accent)


# @proves s-vx1107
def test_diff_line_gutters_and_word_accents():  # {#ut-vr1003}
    vt_line = [
        ("context", 10, 11, "same"),
        ("remove", 11, None, "hello blue world!"),
        ("add", None, 12, "goodbye blue world!"),
    ]
    vvt_part = list(render.format_diff(vt_line, 2))
    assert vvt_part[0][0] == (" 10 11 ", "context")
    assert vvt_part[1][0] == (" 11    ", "remove_accent")
    assert ("hello", "remove_accent") in vvt_part[1][1:]
    assert (" blue world!", "remove") in vvt_part[1]
    assert vvt_part[2][0] == ("    12 ", "add_accent")
    assert ("goodbye", "add_accent") in vvt_part[2][1:]
    assert render.LIGHT_DIFF_RGB["remove"][1] == (252, 236, 234)
    assert render.LIGHT_DIFF_RGB["add"][1] == (224, 250, 227)


# @proves s-vc3004
def test_wrap_preserves_wide_cells_combining_marks_and_roles():  # {#ut-vr1004}
    vt_part = [("x", "context"), ("\t界", "add"), ("e\u0301z", "add_accent")]
    vvt_wrapped = list(render.wrap_diff(vt_part, 6))
    assert vvt_wrapped == [
        [("x", "context"), ("   界", "add"), ("", "add_accent")],
        [("e\u0301z", "add_accent"), ("", "add_accent")],
    ]
    assert list(render.wrap_diff([("x", "context")], 6)) == [[("x", "context")]]


# @proves s-vc3004
def test_cell_clipping_and_padding_uses_display_width():  # {#ut-vr1005}
    assert render.clip_cells("界e\u0301!", 3) == ("界e\u0301", 3)
    assert render.text_width("界e\u0301!") == 4
    assert render.fit_cells("x界", 5) == "x界  "
    assert render.truncate_cells("x界", 2) == "x…"
    assert list(render.diff_cells([("x\t界", "add")], 5)) == [
        (0, "x   ", "add"), (4, " ", "add"),
    ]


# @proves s-vx1105
def test_truecolor_and_environment_background(monkeypatch):  # {#ut-vr1006}
    monkeypatch.setenv("COLORTERM", "truecolor")
    monkeypatch.setenv("COLORFGBG", "15;0")
    assert render.truecolor_terminal()
    assert render.dark_terminal(None, False)
    monkeypatch.setenv("COLORFGBG", "0;15")
    assert not render.dark_terminal(None, False)


# @proves s-vx1105
def test_background_query_keeps_keys(monkeypatch, capsys):  # {#ut-vr1007}
    vn_restore = []
    vc_delay = []
    vc_timeout = []
    yn_reply = b"m\x1b]11;rgb:aa/aa/aa\x07"
    it_n_reply = iter(yn_reply)
    monkeypatch.setattr(render.curses, "get_escdelay", lambda: 500)
    monkeypatch.setattr(render.curses, "set_escdelay", vc_delay.append)
    monkeypatch.setattr(render.curses, "ungetch", vn_restore.append)
    xs_screen = SimpleNamespace(
        getch=lambda: next(it_n_reply, -1), timeout=vc_timeout.append,
    )
    monkeypatch.setenv("COLORFGBG", "15;0")
    assert not render.dark_terminal(xs_screen, True)
    assert vc_delay == [20, 500]
    assert vc_timeout[-1] == -1
    assert vn_restore == [ord("m")]
    assert capsys.readouterr().out == "\x1b]11;?\x1b\\"


# @proves s-vx1112
def test_render_raster_as_centered_terminal_half_blocks(capsys):  # {#ut-vr1008}
    vt_cell = []
    vs_rgb = []
    xs_screen = SimpleNamespace(addstr=lambda *t_cell: vt_cell.append(t_cell))
    t_raster = (1, 2, bytes([255, 0, 20, 0, 30, 255]))
    render.draw_image(xs_screen, t_raster, 3, 3, 5, vs_rgb)
    assert vt_cell == [(4, 3, "-")]
    assert vs_rgb == ["\x1b[5;4H\x1b[38;2;255;0;20;48;2;0;30;255m▀"]
    render.paint_rgb(vs_rgb)
    assert capsys.readouterr().out == "\x1b7" + vs_rgb[0] + "\x1b[0m\x1b8"

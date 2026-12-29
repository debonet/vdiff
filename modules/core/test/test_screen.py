from types import SimpleNamespace

import pytest

from picker_core import screen


class ScreenBuffer:
    def __init__(self, height=24, width=95):
        self.height = height
        self.width = width
        self.calls = []
        self.clear_requested = False

    def getmaxyx(self):
        return self.height, self.width

    def addstr(self, *args):
        self.calls.append(args)

    def erase(self):
        self.calls.clear()

    def refresh(self):
        pass

    def clearok(self, requested):
        self.clear_requested = requested


# @proves s-vx1103
# @proves s-vx1105
# @proves s-vx1107
# {#ut-vd2008}
def test_draw_uses_view_focus_mark_color_and_shared_row_style(monkeypatch):
    monkeypatch.setattr(screen, "truecolor_terminal", lambda: False)
    monkeypatch.setattr(screen, "dark_terminal", lambda *_: False)
    monkeypatch.setattr(screen, "picker_colors", lambda _: {
        "selected": 20, "marked": 24, "context": 0, "remove": 50, "add": 60,
    })
    v_geometry = []
    a_view = SimpleNamespace(
        heading="Example",
        preview_title="Preview",
        lower_focus=True,
        marked=0,
        selected=1,
        image=None,
        inputs=[
            SimpleNamespace(label=s_label, details=["Modified"])
            for s_label in ("first", "second")
        ],
        rows=[
            screen.DisplayRow([(" -old", "remove")]),
            screen.DisplayRow([(" +new", "add")]),
        ],
        offset=0,
        active_row=0,
        status="",
        footer=("Navigation", "Actions"),
        resize=lambda *t_dimensions: v_geometry.append(t_dimensions),
    )
    a_terminal = ScreenBuffer()
    a_screen = screen.Screen(a_terminal)
    a_screen.draw(a_view)
    v_drawn = [(s_text, z_style) for _, _, s_text, z_style in a_terminal.calls]
    assert any(s_text.startswith("┏━ Preview") for s_text, _ in v_drawn)
    assert any("━━▶ first" in s and z == 24 for s, z in v_drawn)
    assert any("second" in s and z == 20 for s, z in v_drawn)
    assert ("›-old", 50) in v_drawn
    assert (" +new", 60) in v_drawn
    assert v_geometry[-1][0] == 92
    a_view.lower_focus = False
    a_screen.draw(a_view)
    assert any(s_text.startswith("┏━ Files") for _, _, s_text, _ in a_terminal.calls)
    a_terminal.height = 7
    a_screen.draw(a_view)
    assert "Resize terminal" in a_terminal.calls[0][2]


# @proves s-vc7601
# {#ut-vc4203}
def test_plain_preview_draws_in_lower_panel_with_file_list(monkeypatch):
    monkeypatch.setattr(screen, "truecolor_terminal", lambda: True)
    monkeypatch.setattr(screen, "dark_terminal", lambda *_: False)
    monkeypatch.setattr(screen, "picker_colors", lambda _: {
        "context": 0, "selected": 20, "marked": 24, "add": 60,
    })
    v_painted = []
    monkeypatch.setattr(screen, "paint_rgb", v_painted.extend)
    v_geometry = []
    a_view = SimpleNamespace(
        heading="Merge files", preview_title="Preview", lower_focus=False,
        selected=1, marked=None, image=None, offset=0, status="",
        inputs=[
            SimpleNamespace(label=s_name, details=[])
            for s_name in ("old.txt", "change.txt")
        ],
        footer=("Navigation", "Actions"),
        plain_preview=True,
        rows=[
            screen.DisplayRow([("first", "remove")]),
            screen.DisplayRow([("line ", "add"), ("two", "context")]),
            screen.DisplayRow([("third", "hunk")]),
            screen.DisplayRow([("fourth", "context")]),
            screen.DisplayRow([("fifth", "context")]),
        ],
        resize=lambda *t_size: v_geometry.append(t_size),
    )
    a_terminal = ScreenBuffer(height=13, width=45)
    a_screen = screen.Screen(a_terminal)
    a_screen.output.append("previous truecolor overlay")
    a_screen.draw(a_view)

    assert v_geometry == [(42, 4)]
    assert a_terminal.clear_requested
    assert any(s_text.startswith("┌─ Files")
               for _, _, s_text, _ in a_terminal.calls)
    assert any("old.txt" in s_text for _, _, s_text, _ in a_terminal.calls)
    assert any("change.txt" in s_text for _, _, s_text, _ in a_terminal.calls)
    assert any(s_text.startswith("┏━ Preview")
               for _, _, s_text, _ in a_terminal.calls)
    assert [t_call for t_call in a_terminal.calls if t_call[1] == 1
            and 6 <= t_call[0] <= 9] == [
        (6, 1, "first".ljust(42), 0),
        (7, 1, "line two".ljust(42), 0),
        (8, 1, "third".ljust(42), 0),
        (9, 1, "fourth".ljust(42), 0),
    ]
    a_view.offset = 1
    a_screen.draw(a_view)
    assert (6, 1, "line two".ljust(42), 0) in a_terminal.calls
    assert (9, 1, "fifth".ljust(42), 0) in a_terminal.calls
    assert not v_painted
    assert not a_view.lower_focus
    a_view.plain_preview = False
    a_view.active_row = None
    a_screen.draw(a_view)
    assert any(s_text.startswith("┏━ Files")
               for _, _, s_text, _ in a_terminal.calls)
    assert any(s_text.startswith("┌─ Preview")
               for _, _, s_text, _ in a_terminal.calls)


# @proves s-vc3004
# {#ut-vc3114}
def test_wrap_row_preserves_the_logical_line_identity():
    a_row = screen.DisplayRow([(" 界wide", "context")], change=5)
    v_row = list(screen.wrap_row(a_row, 4))
    assert len(v_row) == 2
    assert [a_wrapped.change for a_wrapped in v_row] == [5, 5]
    assert all(s_role == "context" for row in v_row for _, s_role in row.parts)


# @proves s-vc7705
# {#ut-vc65m1}
def test_run_dispatches_only_left_presses_on_visible_comparison_rows(monkeypatch):
    a_curses = screen.curses
    monkeypatch.setattr(a_curses, "curs_set", lambda _: None)
    monkeypatch.setattr(screen, "truecolor_terminal", lambda: False)
    monkeypatch.setattr(screen, "dark_terminal", lambda *_: False)
    monkeypatch.setattr(screen, "picker_colors", lambda _: {
        "context": 0, "selected": 20, "marked": 24, "hunk": 30,
    })
    v_mask, vn_clicked, v_key = [], [], []

    def f_mousemask(z_mask):
        v_mask.append(z_mask)
        return z_mask, a_curses.BUTTON2_PRESSED

    monkeypatch.setattr(a_curses, "mousemask", f_mousemask)
    a_view = SimpleNamespace(
        heading="Merge files", preview_title="Merge <- second",
        lower_focus=False, marked=None, selected=1, image=None,
        inputs=[
            SimpleNamespace(label=s_label, details=["Modified"])
            for s_label in ("first", "second")
        ],
        rows=[
            screen.DisplayRow([(" hidden", "context")]),
            screen.DisplayRow([(" hidden too", "context")]),
            screen.DisplayRow([(" summary", "hunk")], section=1),
            screen.DisplayRow([(" line", "context")], change=1),
        ],
        offset=2, active_row=-1, status="", footer=("Navigation", "Actions"),
        action=None, resize=lambda *_: None, click_row=vn_clicked.append,
    )

    def f_press(z_key):
        v_key.append(z_key)
        if z_key == ord("p"):
            a_view.plain_preview = True
        elif z_key == ord("q"):
            a_view.action = "quit"

    a_view.press = f_press
    a_terminal = ScreenBuffer()
    it_input = iter([
        (a_curses.BUTTON1_PRESSED, 7, 0),
        (a_curses.BUTTON1_RELEASED, 7, 0),
        (a_curses.BUTTON2_PRESSED, 7, 0),
        (a_curses.BUTTON1_PRESSED, 7, 1),
        (a_curses.BUTTON1_PRESSED, 7, -1),
        (a_curses.BUTTON1_PRESSED, 0, 0),
        (a_curses.BUTTON1_PRESSED, 7, 2),
        ord("p"),
        (a_curses.BUTTON1_PRESSED, 7, 0),
        ord("q"),
    ])
    t_mouse = ()

    def f_getch():
        nonlocal t_mouse
        x_input = next(it_input)
        if isinstance(x_input, int):
            return x_input
        z_mask, n_x, d_y = x_input
        n_text_top = next(
            (n_y for n_y, n_col, s_text, _ in a_terminal.calls
             if n_col == 1 and s_text.strip() == "summary"),
            0,
        )
        t_mouse = 0, n_x, n_text_top + d_y, 0, z_mask
        return a_curses.KEY_MOUSE

    a_terminal.getch = f_getch
    monkeypatch.setattr(a_curses, "getmouse", lambda: t_mouse)
    screen.run_screen(a_terminal, a_view)
    assert vn_clicked == [2, 3]
    assert v_key == [ord("p"), ord("q")]
    assert v_mask == [a_curses.BUTTON1_PRESSED, a_curses.BUTTON2_PRESSED]


# @proves s-vc7704
# {#ut-vc77b1}
def test_footer_button_dispatches_its_key_in_comparison_and_preview(monkeypatch):
    a_curses = screen.curses
    monkeypatch.setattr(a_curses, "curs_set", lambda _: None)
    monkeypatch.setattr(
        a_curses, "mousemask", lambda z_mask: (z_mask, 0),
    )
    monkeypatch.setattr(screen, "truecolor_terminal", lambda: False)
    monkeypatch.setattr(screen, "dark_terminal", lambda *_: False)
    monkeypatch.setattr(screen, "picker_colors", lambda _: {
        "context": 0, "selected": 20, "marked": 24,
    })
    v_key = []
    a_view = SimpleNamespace(
        heading="Merge files", preview_title="Merge <- second",
        lower_focus=True, marked=None, selected=1, image=None,
        inputs=[
            SimpleNamespace(label=s_label, details=[])
            for s_label in ("first", "second")
        ],
        rows=[screen.DisplayRow([("line", "context")])],
        offset=0, active_row=-1, status="", footer=("Navigation", "Actions"),
        footer_button=("[u Undo]", ord("u")), plain_preview=False,
        action=None, resize=lambda *_: None,
    )

    def f_press(z_key):
        v_key.append(z_key)
        if z_key == ord("p"):
            a_view.plain_preview = True
        elif z_key == ord("q"):
            a_view.action = "quit"

    a_view.press = f_press
    a_terminal = ScreenBuffer()
    n_button = a_terminal.width - 3 - len("[u Undo]") + 1
    n_footer = a_terminal.height - 1
    it_input = iter([
        (n_button - 1, n_footer),
        (n_button, n_footer),
        ord("p"),
        (n_button + len("[u Undo]") - 1, n_footer),
        (n_button + len("[u Undo]"), n_footer),
        (n_button, n_footer - 1),
        ord("q"),
    ])
    t_mouse = ()

    def f_getch():
        nonlocal t_mouse
        x_input = next(it_input)
        if isinstance(x_input, int):
            return x_input
        n_x, n_y = x_input
        t_mouse = 0, n_x, n_y, 0, a_curses.BUTTON1_PRESSED
        return a_curses.KEY_MOUSE

    a_terminal.getch = f_getch
    monkeypatch.setattr(a_curses, "getmouse", lambda: t_mouse)
    screen.run_screen(a_terminal, a_view)
    assert any(t_call[:3] == (n_footer, n_button, "[u Undo]")
               for t_call in a_terminal.calls)
    assert v_key == [ord("u"), ord("p"), ord("u"), ord("q")]


# @proves s-vc9101
# @proves s-vc9207
# {#ut-vc91f1}
@pytest.mark.parametrize("s_status", ["", "Nothing to undo"])
@pytest.mark.parametrize("t_button", [None, ("[u Undo]", ord("u"))])
def test_draw_reserves_shortcut_rows_below_the_comparison(
    monkeypatch, s_status, t_button,
):
    monkeypatch.setattr(screen, "truecolor_terminal", lambda: False)
    monkeypatch.setattr(screen, "dark_terminal", lambda *_: False)
    monkeypatch.setattr(screen, "picker_colors", lambda _: {
        "context": 0, "selected": 20, "marked": 24,
    })
    v_geometry = []
    a_view = SimpleNamespace(
        heading="Merge files", preview_title="Merge <- second",
        lower_focus=True, marked=None, selected=1, image=None,
        inputs=[
            SimpleNamespace(label=s_label, details=[])
            for s_label in ("first", "second")
        ],
        rows=[screen.DisplayRow([("line", "context")])],
        offset=0, active_row=-1, status=s_status,
        shortcut_rows=lambda *_: ("     m - merge", "ctrl-z - undo", "o - open"),
        footer_button=t_button,
        resize=lambda *t_size: v_geometry.append(t_size),
    )
    a_terminal = ScreenBuffer()
    screen.Screen(a_terminal).draw(a_view)
    n_status = a_terminal.height - 1
    b_action_row = bool(s_status or t_button)
    assert v_geometry == [(92, 13 if b_action_row else 14)]
    for d_offset, s_text in enumerate(
        ("     m - merge", "ctrl-z - undo", "o - open"),
        start=-3 if b_action_row else -2,
    ):
        assert any(
            (n_row, n_column, s_drawn.rstrip()) == (n_status + d_offset, 1, s_text)
            for n_row, n_column, s_drawn, *_ in a_terminal.calls
        )
    if s_status:
        assert any(
            (n_row, n_column, s_drawn.rstrip()) == (n_status, 1, s_status)
            for n_row, n_column, s_drawn, *_ in a_terminal.calls
        )
    assert any(
        t_call[0] == n_status and t_call[2] == "[u Undo]"
        for t_call in a_terminal.calls
    ) == bool(t_button)

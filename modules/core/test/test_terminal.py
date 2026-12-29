from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from picker_core import terminal


# @proves s-vd1008
# @proves s-vd1002
# @proves s-vx1110
# {#ut-vd2001}
def test_read_inputs_in_order_and_validate(tmp_path):
    v_path = [tmp_path / "first", tmp_path / "second"]
    v_path[0].write_text("hello")
    v_path[1].write_bytes(b"x" * 2_000_001)

    v_input = terminal.read_inputs(v_path)

    assert [a_input.path for a_input in v_input] == v_path
    assert [a_input.label for a_input in v_input] == list(map(str, v_path))
    assert v_input[0].contents == b"hello"
    assert len(v_input[0].details) >= 1
    with pytest.raises(ValueError, match="2,000,000"):
        _ = v_input[1].contents
    with pytest.raises(OSError, match="missing"):
        terminal.read_inputs([tmp_path / "missing"])
    with pytest.raises(OSError, match="regular file"):
        terminal.read_inputs([tmp_path])


# @proves s-vd1002
# @proves s-vd1003
# @proves s-vd1007
# @proves s-vd1008
# {#ut-vc3111}
def test_command_parses_paths_and_reports_cli_errors(tmp_path, monkeypatch, capsys):
    path_a = tmp_path / "-first"
    path_b = tmp_path / "second"
    path_a.write_text("a")
    path_b.write_text("b")
    monkeypatch.chdir(tmp_path)
    v_seen = []
    monkeypatch.setattr(terminal, "run_terminal", v_seen.append)

    def command(*args):
        return terminal.run_command("demo", args, "Demo", tuple, lambda _: 7)

    with pytest.raises(SystemExit) as a_help:
        command("--help")
    assert a_help.value.code == 0
    assert "usage: demo" in capsys.readouterr().out
    with pytest.raises(SystemExit) as a_invalid:
        command("second")
    assert a_invalid.value.code == 2
    assert "at least two files" in capsys.readouterr().err
    assert command("--", "-first", "second") == 7
    assert [a_input.path for a_input in v_seen[0]] == [path_a, path_b]
    assert command("second", "missing") == 1
    assert "missing" in capsys.readouterr().err
    assert len(v_seen) == 1

    def fail(_):
        raise OSError("terminal unavailable")

    monkeypatch.setattr(terminal, "run_terminal", fail)
    assert command("--", "-first", "second") == 1
    assert "terminal unavailable" in capsys.readouterr().err


# @proves s-vc3001
# @proves s-vd1007
# {#ut-vd2007}
def test_terminal_io_restores_both_descriptors(monkeypatch):
    at_descriptors = {}
    vn_closed = []
    monkeypatch.setattr(terminal.os, "isatty", lambda _: False)
    monkeypatch.setattr(terminal.os, "open", lambda *_: 17)
    monkeypatch.setattr(terminal.os, "dup", lambda n: n + 20)
    monkeypatch.setattr(terminal.os, "close", vn_closed.append)
    monkeypatch.setattr(
        terminal.os, "dup2",
        lambda n_source, n_target: at_descriptors.update({n_target: n_source}),
    )

    with pytest.raises(KeyboardInterrupt):
        with terminal.terminal_io():
            assert at_descriptors == {0: 17, 1: 17}
            raise KeyboardInterrupt
    assert at_descriptors == {0: 20, 1: 21}
    assert vn_closed == [20, 21, 17]

    def missing(*_):
        raise OSError("no controlling terminal")

    monkeypatch.setattr(terminal.os, "open", missing)
    with pytest.raises(OSError, match="interactive terminal"):
        with terminal.terminal_io():
            pytest.fail("terminal redirect should fail without a terminal")


# @proves s-vc9102
# {#ut-vc91k1}
def test_terminal_captures_ctrl_z_and_restores_the_binding(monkeypatch):
    v_changed = []
    a_termios = terminal.termios
    v_characters = [b"\0"] * a_termios.NCCS
    v_characters[a_termios.VSUSP] = b"\x1a"
    v_original = [0, 0, 0, a_termios.ISIG, 0, 0, v_characters]
    a_view = SimpleNamespace(capture_ctrl_z=True)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(terminal, "terminal_io", nullcontext)
    monkeypatch.setattr(terminal.os, "fpathconf", lambda *_: 255)
    monkeypatch.setattr(a_termios, "tcgetattr", lambda _: v_original)
    monkeypatch.setattr(a_termios, "tcsetattr", lambda *t: v_changed.append(t))

    def wrapper(_, view):
        assert view is a_view
        assert len(v_changed) == 1
        n_descriptor, z_when, v_settings = v_changed[0]
        assert n_descriptor == 0 and z_when == a_termios.TCSANOW
        assert v_settings[3] & a_termios.ISIG
        assert v_settings[6][a_termios.VSUSP] == b"\xff"
        raise KeyboardInterrupt

    monkeypatch.setattr(terminal.curses, "wrapper", wrapper)
    with pytest.raises(KeyboardInterrupt):
        terminal.run_terminal(a_view)
    assert v_original[6][a_termios.VSUSP] == b"\x1a"
    assert v_changed[-1] == (0, a_termios.TCSANOW, v_original)


# @proves s-vx1103
# @proves s-vc4202
# {#ut-vc3112}
def test_common_keys_toggle_focus_and_open_selected_file(monkeypatch):
    v_opened = []
    monkeypatch.setattr(terminal, "launch_associated", v_opened.append)
    a_view = SimpleNamespace(
        lower_focus=False, selected=1, status="",
        inputs=[SimpleNamespace(path=Path(name)) for name in ("a", "b")],
    )
    assert terminal.press_common(a_view, 9)
    assert a_view.lower_focus
    assert terminal.press_common(a_view, ord("o"))
    assert v_opened == [Path("b")]
    assert not terminal.press_common(a_view, ord("m"))


# @proves s-vx1112
# {#ut-vc3115}
def test_image_keys_adjust_comparison_scale_and_mode():
    a_view = SimpleNamespace(
        image=SimpleNamespace(marked=True), scale=-1, absolute=False,
    )
    terminal.press_image(a_view, terminal.curses.KEY_UP)
    assert a_view.scale == 0
    terminal.press_image(a_view, terminal.curses.KEY_DOWN)
    assert a_view.scale == -1
    terminal.press_image(a_view, terminal.curses.KEY_RIGHT)
    assert a_view.absolute
    a_view.image.marked = None
    terminal.press_image(a_view, terminal.curses.KEY_LEFT)
    assert a_view.absolute

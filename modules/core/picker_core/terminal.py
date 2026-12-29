import argparse
import curses
import os
import sys
import termios
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime
from functools import cached_property
from pathlib import Path

from .comparison import display_text
from .media import inspect_media, launch_associated, open_regular
from .screen import run_screen


FILE_LIMIT = 2_000_000


# @implements s-vd1008
# @implements s-vd1002
# @implements s-vx1110
# @tested-by #ut-vd2001
# #im-68b4214c
@dataclass
class FileInput:
    path: Path
    label: str
    size: int
    modified: float
    created: float | None

    @property
    def details(self):
        times = [("Modified", self.modified), ("Created", self.created)]
        return [
            f"{label}: {datetime.fromtimestamp(value):%Y-%m-%d  %I:%M:%S %p}"
            for label, value in times if value is not None
        ]

    @cached_property
    def media(self):
        return inspect_media(self.path)

    @cached_property
    def contents(self):
        with open_regular(self.path) as stream:
            data = stream.read(FILE_LIMIT + 1)
        if len(data) > FILE_LIMIT:
            limit = f"{FILE_LIMIT:,}"
            raise ValueError(f"Text comparisons support up to {limit} bytes.")
        return data


def read_inputs(paths):
    inputs = []
    for argument in paths:
        label = display_text(str(argument).encode(
            "utf-8", errors="backslashreplace",
        ))
        try:
            path = Path(argument).resolve(strict=True)
            with open_regular(path) as stream:
                info = os.fstat(stream.fileno())
        except (OSError, RuntimeError) as error:
            message = getattr(error, "strerror", None) or str(error)
            raise OSError(f"{label}: {message}") from error
        inputs.append(FileInput(
            path, label, info.st_size, info.st_mtime,
            getattr(info, "st_birthtime", None),
        ))
    return inputs


# @implements s-vc3001
# @implements s-vd1007
# @tested-by #ut-vd2007
# #im-6be0e6b3
@contextmanager
def terminal_io():
    if os.isatty(0) and os.isatty(1):
        yield
        return
    try:
        terminal = os.open("/dev/tty", os.O_RDWR)
    except OSError:
        if not os.isatty(0):
            raise OSError("an interactive terminal is required") from None
        terminal = os.open(os.ttyname(0), os.O_RDWR | os.O_NOCTTY)
    saved = []
    try:
        sys.stdout.flush()
        for descriptor in (0, 1):
            saved.append(os.dup(descriptor))
            os.dup2(terminal, descriptor)
        yield
    finally:
        for descriptor, previous in enumerate(saved):
            os.dup2(previous, descriptor)
            os.close(previous)
        os.close(terminal)


# @implements s-vc9102
# @tested-by #ut-vc91k1
# #im-3ba073fc
@contextmanager
def _ctrl_z_input():
    v_original = termios.tcgetattr(0)
    v_settings = [*v_original[:6], v_original[6].copy()]
    v_settings[6][termios.VSUSP] = bytes([os.fpathconf(0, "PC_VDISABLE")])
    termios.tcsetattr(0, termios.TCSANOW, v_settings)
    try:
        yield
    finally:
        termios.tcsetattr(0, termios.TCSANOW, v_original)


def run_terminal(view):
    if os.environ.get("TERM") in (None, "", "dumb"):
        raise ValueError("an interactive terminal with a usable TERM is required")
    b_ctrl_z = getattr(view, "capture_ctrl_z", False)
    with terminal_io(), (_ctrl_z_input() if b_ctrl_z else nullcontext()):
        curses.wrapper(run_screen, view)


# @implements s-vd1008
# @implements s-vd1002
# @implements s-vd1003
# @implements s-vd1007
# @tested-by #ut-vc3111
# #im-49a660c4
def run_command(program, arguments, description, make_picker, finish):
    parser = argparse.ArgumentParser(
        prog=program, description=description,
        usage="%(prog)s <file1> <file2> [<fileN> ...]",
    )
    parser.add_argument("files", nargs="+", metavar="file")
    options = parser.parse_args(arguments)
    if len(options.files) < 2:
        parser.error("at least two files are required")

    try:
        view = make_picker(read_inputs(options.files))
        run_terminal(view)
        return finish(view)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, curses.error) as error:
        print(f"{program}: {error}", file=sys.stderr)
        return 1


# @implements s-vx1103
# @implements s-vc4202
# @tested-by #ut-vc3112
# #im-40ddd454
def press_common(view, key):
    if key == 9:
        view.lower_focus = not view.lower_focus
    elif key == ord("o"):
        try:
            launch_associated(view.inputs[view.selected].path)
        except OSError as error:
            view.status = str(error)
    else:
        return False
    return True


# @implements s-vx1112
# @tested-by #ut-vc3115
# #im-d688d7f9
def press_image(view, key):
    if view.image.marked is None:
        return
    if key == curses.KEY_UP:
        view.scale = min(8, view.scale + 1)
    elif key == curses.KEY_DOWN:
        view.scale = max(-8, view.scale - 1)
    elif key in (curses.KEY_LEFT, curses.KEY_RIGHT):
        view.absolute = not view.absolute

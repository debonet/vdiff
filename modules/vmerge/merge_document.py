from dataclasses import dataclass
from itertools import islice

from picker_core.comparison import line_pairs


@dataclass(frozen=True, slots=True)
class MergeLine:
    merged: bytes | None
    change: bytes | None


@dataclass(frozen=True, slots=True)
class _UndoEdit:
    n_start: int
    c_replacement: int
    ty_previous: tuple[bytes, ...]


def _merged_lines(va_line):
    return (a_line.merged for a_line in va_line if a_line.merged is not None)


def _render_lines(vy_line):
    vy_result = bytearray()
    for y_line in vy_line:
        if vy_result and vy_result[-1] != 10:
            vy_result.extend(b"\n")
        vy_result.extend(y_line)
    return bytes(vy_result)


# @implements s-vr4204
# @implements s-vr3107
# @implements s-vr3108
# @implements s-vr6503
# @implements s-vr7702
# @implements s-vr7703
# @implements s-vm1107
# @tested-by #ut-vm1001
# @tested-by #ut-vm1002
# @tested-by #ut-vmcmp1
# @tested-by #ut-vr65d1
# @tested-by #ut-vr77d1
# @tested-by #ut-vr77d2
# @tested-by #ut-vr77d3
# @tested-by #ut-vr77d4
# #im-4ce5a8e5
class MergeDocument:
    def __init__(self, y_base, y_change):
        self._va_undo = []
        self._align(y_base, y_change)

    def _align(self, y_base, y_change):
        self.lines = [
            MergeLine(y_merged, y_selected)
            for y_merged, y_selected in line_pairs(y_base, y_change)
        ]

    def compare(self, y_change):
        self._align(self.result(), y_change)

    def toggle(self, n_line):
        self.toggle_run(n_line, n_line + 1)

    def toggle_run(self, n_start, n_stop):
        n_start, n_stop, _ = slice(n_start, n_stop).indices(len(self.lines))
        va_previous = self.lines[n_start:n_stop]
        if not va_previous:
            return
        va_replacement = [
            MergeLine(
                a_line.change if a_line.merged is None else None,
                a_line.change,
            )
            for a_line in va_previous
            if a_line.change is not None
        ]
        ty_previous = tuple(_merged_lines(va_previous))
        c_replacement = sum(1 for _ in _merged_lines(va_replacement))
        self._va_undo.append(self._inverse(
            n_start, n_stop, ty_previous, c_replacement,
        ))
        self.lines[n_start:n_stop] = va_replacement

    def _inverse(self, n_start, n_stop, ty_previous, c_replacement):
        n_merged = 0
        y_preceding = None
        for y_preceding in _merged_lines(islice(self.lines, n_start)):
            n_merged += 1
        b_boundary_may_change = (
            y_preceding is not None
            and not y_preceding.endswith(b"\n")
            and bool(ty_previous) != bool(c_replacement)
        )
        vy_following = _merged_lines(islice(self.lines, n_stop, None))
        if b_boundary_may_change and next(vy_following, None) is None:
            n_merged -= 1
            c_replacement += 1
            ty_previous = (y_preceding, *ty_previous)
        return _UndoEdit(n_merged, c_replacement, ty_previous)

    def undo(self, y_change: bytes) -> bool:
        if not self._va_undo:
            return False
        a_edit = self._va_undo[-1]
        vy_merged = list(_merged_lines(self.lines))
        n_start = a_edit.n_start
        vy_merged[n_start:n_start + a_edit.c_replacement] = a_edit.ty_previous
        self._align(_render_lines(vy_merged), y_change)
        self._va_undo.pop()
        return True

    def result(self):
        return _render_lines(_merged_lines(self.lines))

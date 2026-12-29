from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import islice, takewhile


# @implements s-vx1107
# @tested-by #ut-vd1203
# #im-f040c102
def display_text(raw: bytes) -> str:
    return "".join(
        ch if ch.isprintable() or ch == "\t" else repr(ch)[1:-1]
        for ch in raw.decode("utf-8", errors="replace")
    )


def _lines(y_content):
    *vy_complete, y_last = y_content.split(b"\n")
    vy_lines = [y_line + b"\n" for y_line in vy_complete]
    if y_last:
        vy_lines.append(y_last)
    return vy_lines


def _matching_prefix(vy_reference, vy_selected):
    return sum(1 for _ in takewhile(
        lambda t_line: t_line[0] == t_line[1], zip(vy_reference, vy_selected),
    ))


def _interior_codes(vy_reference, vy_selected):
    ac_reference = Counter(vy_reference)
    ac_selected = Counter(vy_selected)
    ac_pairs = {
        y_line: c_reference * ac_selected[y_line]
        for y_line, c_reference in ac_reference.items()
    }
    c_pair = sum(ac_pairs.values())

    def b_popular(y_line):
        return ac_pairs.get(y_line, 0) > 2_000

    return SequenceMatcher(
        b_popular if c_pair > 2_000_000 else None,
        vy_reference, vy_selected, autojunk=False,
    ).get_opcodes()


def _codes(vy_reference, vy_selected):
    c_common = min(len(vy_reference), len(vy_selected))
    c_prefix = _matching_prefix(vy_reference, vy_selected)
    c_remaining = c_common - c_prefix
    c_suffix = _matching_prefix(
        islice(reversed(vy_reference), c_remaining),
        islice(reversed(vy_selected), c_remaining),
    )
    n_end_ref = len(vy_reference) - c_suffix
    n_end_sel = len(vy_selected) - c_suffix
    if c_prefix:
        yield ("equal", 0, c_prefix, 0, c_prefix)
    for s_kind, n_ref, n_ref_end, n_sel, n_sel_end in _interior_codes(
        vy_reference[c_prefix:n_end_ref], vy_selected[c_prefix:n_end_sel],
    ):
        yield (
            s_kind, n_ref + c_prefix, n_ref_end + c_prefix,
            n_sel + c_prefix, n_sel_end + c_prefix,
        )
    if c_suffix:
        yield (
            "equal", n_end_ref, len(vy_reference), n_end_sel, len(vy_selected),
        )


def _raw_rows(vt_code, vy_reference, vy_selected):
    for s_kind, n_ref, n_ref_end, n_sel, n_sel_end in vt_code:
        if s_kind == "equal":
            for n_old in range(n_ref, n_ref_end):
                n_new = n_sel + n_old - n_ref
                yield ("context", n_old, n_new, vy_reference[n_old])
            continue
        for n_old in range(n_ref, n_ref_end):
            yield ("remove", n_old, None, vy_reference[n_old])
        for n_new in range(n_sel, n_sel_end):
            yield ("add", None, n_new, vy_selected[n_new])


# @implements s-vc3002
# @tested-by #ut-vc3113
# #im-9820ee46
def line_pairs(reference: bytes, selected: bytes):
    vy_reference, vy_selected = _lines(reference), _lines(selected)
    for _, n_old, n_new, y_line in _raw_rows(
        _codes(vy_reference, vy_selected), vy_reference, vy_selected,
    ):
        yield (y_line if n_old is not None else None,
               y_line if n_new is not None else None)


# @------
@dataclass(frozen=True, slots=True)
class Row:
    kind: str
    old: int | None
    new: int | None
    text: str
    change: int | None = None


@dataclass(frozen=True, slots=True)
class _Rows:
    vt_code: list
    vy_reference: list[bytes]
    vy_selected: list[bytes]

    def __iter__(self):
        for s_kind, n_old, n_new, y_line in _raw_rows(
            self.vt_code, self.vy_reference, self.vy_selected,
        ):
            yield Row(
                s_kind,
                n_old + 1 if n_old is not None else None,
                n_new + 1 if n_new is not None else None,
                display_text(y_line.removesuffix(b"\n")),
            )


@dataclass(slots=True)
class Section:
    title: str | None
    rows: _Rows | list[Row]
    expanded: bool = True


def _range_label(n_start, n_stop):
    c_line = n_stop - n_start
    if not c_line:
        return f"{n_start},0"
    if c_line == 1:
        return str(n_start + 1)
    return f"{n_start + 1},{c_line}"


def _hunk_heading(vt_code):
    s_reference = _range_label(vt_code[0][1], vt_code[-1][2])
    s_selected = _range_label(vt_code[0][3], vt_code[-1][4])
    return f"@@ -{s_reference} +{s_selected} @@"


def _gap(t_code, vy_reference, vy_selected):
    c_gap = t_code[2] - t_code[1]
    s_label = "line" if c_gap == 1 else "lines"
    return Section(
        f"{c_gap} unchanged {s_label}",
        _Rows([t_code], vy_reference, vy_selected), expanded=False,
    )


def _sections(vt_code, vy_reference, vy_selected):
    if not vt_code or all(t_code[0] == "equal" for t_code in vt_code):
        a_message = Row("context", None, None, "No differences.", None)
        yield Section(None, [a_message])
        if vt_code:
            yield _gap(vt_code[0], vy_reference, vy_selected)
        return

    vt_hunk = []
    for n, t_code in enumerate(vt_code):
        s_kind, n_ref, n_ref_end, n_sel, n_sel_end = t_code
        c_line = n_ref_end - n_ref
        c_left = 3 if n > 0 else 0
        c_right = 3 if n < len(vt_code) - 1 else 0
        if s_kind != "equal" or c_line <= c_left + c_right:
            vt_hunk.append(t_code)
            continue
        if c_left:
            vt_hunk.append((
                "equal", n_ref, n_ref + c_left, n_sel, n_sel + c_left,
            ))
            yield Section(
                _hunk_heading(vt_hunk),
                _Rows(vt_hunk, vy_reference, vy_selected),
            )
        t_gap = (
            "equal", n_ref + c_left, n_ref_end - c_right,
            n_sel + c_left, n_sel_end - c_right,
        )
        yield _gap(t_gap, vy_reference, vy_selected)
        vt_hunk = []
        if c_right:
            vt_hunk.append((
                "equal", n_ref_end - c_right, n_ref_end,
                n_sel_end - c_right, n_sel_end,
            ))
    if vt_hunk:
        yield Section(
            _hunk_heading(vt_hunk), _Rows(vt_hunk, vy_reference, vy_selected),
        )


# @implements s-vc3003
# @tested-by #ut-vd1201
# @tested-by #ut-vd1202
# @tested-by #ut-vd1204
# @tested-by #ut-vd1205
# @tested-by #ut-vd1206
# @tested-by #ut-vd1207
# #im-34b0ad3e
class TextComparison:
    def __init__(self, reference: bytes, selected: bytes):
        vy_reference, vy_selected = _lines(reference), _lines(selected)
        vt_code = list(_codes(vy_reference, vy_selected))
        self.sections = list(_sections(vt_code, vy_reference, vy_selected))
        self.digits = max(2, len(str(max(len(vy_reference), len(vy_selected)))))

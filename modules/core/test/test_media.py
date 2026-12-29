import subprocess
import sys
from types import SimpleNamespace

import pytest

from picker_core import media


# @proves s-vx1111
def test_binary_recognition_preserves_valid_utf8_prefixes():  # {#ut-vr2001}
    assert media.binary_sample(b"\x00\x80", final=True)
    assert media.binary_sample(b"ASCII\x00", final=True)
    assert media.binary_sample(b"prefix\xe2", final=True)
    assert not media.binary_sample(b"prefix\xe2")
    assert not media.binary_sample("æ\r\n\t".encode(), final=True)


# @proves s-vx1111
def test_binary_size_comparison_is_signed_and_readable():  # {#ut-vr2002}
    assert media.binary_sizes(10_000) == ["Size: 10,000 bytes"]
    assert media.binary_sizes(10_000, 10_024) == [
        "Size: 10,000 bytes", "Marked: 10,024 bytes", "Difference: -24 bytes",
    ]
    assert media.binary_sizes(10_024, 10_000)[-1] == "Difference: +24 bytes"
    assert media.binary_sizes(0, 0)[-1] == "Difference: +0 bytes"


# @proves s-vx1111
def test_inspection_reports_binary_size(tmp_path):  # {#ut-vr2003}
    path_file = tmp_path / "example.bin"
    path_file.write_bytes(bytes(12_345))
    x_media = media.inspect_media(path_file)
    assert x_media.size == 12_345
    assert x_media.binary
    assert x_media.image is None


# @proves s-vx1112
def test_images_share_canvas_and_use_mode_and_scale():  # {#ut-vr2004}
    raster_focused = media.Raster(2, 1, 2, 1, bytes([10, 40, 0, 255] * 2))
    raster_marked = media.Raster(1, 1, 1, 1, bytes([30, 10, 0, 255]))
    x_preview = media.ImageComparison(raster_focused)
    x_diff = media.ImageComparison(raster_focused, raster_marked)
    assert x_preview.pixels(2, 3, 1, False) == (2, 1, bytes([10, 40, 0] * 2))
    assert x_diff.pixels(2, 3, 1, False) == (
        2, 1, bytes([107, 157, 127, 137, 167, 127]),
    )
    assert x_diff.pixels(2, 3, 0.5, True) == (
        2, 1, bytes([20, 30, 0, 10, 40, 0]),
    )
    assert x_diff.pixels(2, 3, 2, True) == (
        2, 1, bytes([80, 120, 0, 40, 160, 0]),
    )


# @proves s-vx1112
@pytest.mark.skipif(sys.platform != "darwin", reason="macOS ImageIO required")
def test_macos_inspects_a_real_image(tmp_path):  # {#ut-vr2005}
    path_gif = tmp_path / "image.gif"
    path_gif.write_bytes(bytes.fromhex(
        "47494638396101000100800000000000ffffff21f90401000000002c"
        "00000000010001000002024401003b"
    ))
    x_media = media.inspect_media(path_gif)
    assert x_media.binary
    assert x_media.image is not None
    assert x_media.image.original_width == x_media.image.original_height == 1


# @proves s-vc4202
def test_open_uses_absolute_path(monkeypatch, tmp_path):  # {#ut-vr2006}
    vt_call = []
    monkeypatch.setattr(media.sys, "platform", "darwin")
    monkeypatch.chdir(tmp_path)

    def f_run(vs_command, **a_option):
        vt_call.append((vs_command, a_option))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(media.subprocess, "run", f_run)
    media.launch_associated("-draft with spaces.txt")
    vs_command, a_option = vt_call[0]
    assert vs_command == [
        "/usr/bin/open", str(tmp_path / "-draft with spaces.txt"),
    ]
    assert a_option["stdin"] == subprocess.DEVNULL
    assert a_option["stdout"] == subprocess.DEVNULL


# @proves s-vd1002
def test_open_regular_checks_type_before_reading(tmp_path):  # {#ut-vr2007}
    path_file = tmp_path / "example"
    path_file.write_bytes(b"contents")
    with media.open_regular(path_file) as x_stream:
        assert x_stream.read() == b"contents"
    with pytest.raises(OSError, match="Only regular files"):
        media.open_regular(tmp_path)

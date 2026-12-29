import codecs
import ctypes
import os
import stat
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache


# @implements s-vd1002
# @tested-by #ut-vr2007
# #im-de09fe19
def open_regular(path):
    st_original = os.lstat(path)
    if not stat.S_ISREG(st_original.st_mode):
        raise OSError("Only regular files can be opened.")
    z_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    x_stream = os.fdopen(os.open(path, z_flags), "rb")
    try:
        if not os.path.samestat(st_original, os.fstat(x_stream.fileno())):
            raise OSError("File changed while it was being opened.")
    except BaseException:
        x_stream.close()
        raise
    return x_stream


# @implements s-vx1111
# @tested-by #ut-vr2001
# #im-99d8cc20
def binary_sample(vy_sample, *, final=False):
    try:
        s_text = codecs.getincrementaldecoder("utf-8-sig")().decode(
            vy_sample, final=final,
        )
    except UnicodeDecodeError:
        return True
    return any(
        (ord(ch) < 32 and ch not in "\n\r\t\f") or "\x7f" <= ch <= "\x9f"
        for ch in s_text
    )


# @implements s-vx1111
# @tested-by #ut-vr2002
# #im-d222bd93
def binary_sizes(c_focused, c_marked=None):
    vs_line = [f"Size: {c_focused:,} bytes"]
    if c_marked is not None:
        vs_line.extend((
            f"Marked: {c_marked:,} bytes",
            f"Difference: {c_focused - c_marked:+,} bytes",
        ))
    return vs_line


# @implements s-vx1112
# @tested-by #ut-vr2004
# #im-c404fd4d
@dataclass(frozen=True)
class Raster:
    original_width: int
    original_height: int
    width: int
    height: int
    rgba: bytes

    def rgb_canvas(self, c_width, c_height, r_factor):
        c_scaled_width = max(
            1, min(c_width, round(self.original_width * r_factor)),
        )
        c_scaled_height = max(
            1, min(c_height, round(self.original_height * r_factor)),
        )
        vn_column = [
            (2 * n + 1) * self.width // (2 * c_scaled_width) * 4
            for n in range(c_scaled_width)
        ]
        vy_result = bytearray(c_width * c_height * 3)
        for n_row in range(c_scaled_height):
            n_source = (2 * n_row + 1) * self.height // (2 * c_scaled_height)
            n_start = n_source * self.width * 4
            vy_row = b"".join(
                self.rgba[n_start + n:n_start + n + 3] for n in vn_column
            )
            n_offset = n_row * c_width * 3
            vy_result[n_offset:n_offset + len(vy_row)] = vy_row
        return vy_result


@dataclass(frozen=True)
class ImageComparison:
    focused: Raster
    marked: Raster | None = None

    def pixels(self, c_max_width, c_max_height, r_scale, b_absolute):
        c_original_width = self.focused.original_width
        c_original_height = self.focused.original_height
        if self.marked is not None:
            c_original_width = max(c_original_width, self.marked.original_width)
            c_original_height = max(
                c_original_height, self.marked.original_height,
            )
        r_factor = min(
            c_max_width / c_original_width, c_max_height / c_original_height,
        )
        c_width = max(1, min(c_max_width, round(c_original_width * r_factor)))
        c_height = max(
            1, min(c_max_height, round(c_original_height * r_factor)),
        )
        vy_focused = self.focused.rgb_canvas(c_width, c_height, r_factor)
        if self.marked is None:
            return c_width, c_height, bytes(vy_focused)
        vy_marked = self.marked.rgb_canvas(c_width, c_height, r_factor)
        if b_absolute:
            vy_level = [min(255, round(2 * r_scale * z)) for z in range(256)]
            vy_rgb = bytes(
                vy_level[abs(y_focused - y_marked)]
                for y_focused, y_marked in zip(vy_focused, vy_marked)
            )
        else:
            vy_level = [
                max(0, min(255, round(z * r_scale + 127)))
                for z in range(-255, 256)
            ]
            vy_rgb = bytes(
                vy_level[y_focused - y_marked + 255]
                for y_focused, y_marked in zip(vy_focused, vy_marked)
            )
        return c_width, c_height, vy_rgb


# @implements s-vx1111
# @implements s-vx1112
# @tested-by #ut-vr2003
# @tested-by #ut-vr2005
# #im-8ab04f03
IMAGE_BYTES_LIMIT = 64 * 1024 * 1024
IMAGE_PIXEL_LIMIT = 100_000_000
THUMBNAIL_LIMIT = 512


@dataclass(frozen=True)
class FileMedia:
    size: int
    binary: bool
    image: Raster | None


def inspect_media(path):
    with open_regular(path) as x_stream:
        c_size = os.fstat(x_stream.fileno()).st_size
        vy_sample = x_stream.read(8192)
        b_binary = binary_sample(vy_sample, final=len(vy_sample) == c_size)
        x_image = None
        if sys.platform == "darwin" and c_size <= IMAGE_BYTES_LIMIT and (
            b_binary or b"<svg" in vy_sample[:1024]
        ):
            x_stream.seek(0)
            vy_data = x_stream.read(IMAGE_BYTES_LIMIT + 1)
            if len(vy_data) <= IMAGE_BYTES_LIMIT:
                x_image = _image_decoder().decode(vy_data)
        return FileMedia(c_size, b_binary or x_image is not None, x_image)


@lru_cache(maxsize=1)
def _image_decoder():
    return ImageIO()


CF_NUMBER_INT64 = 4
BITMAP_RGBA_PREMULTIPLIED = 0x4001


class Rectangle(ctypes.Structure):
    _fields_ = [
        (s_name, ctypes.c_double) for s_name in ("x", "y", "width", "height")
    ]


class ImageIO:
    def __init__(self):
        def fw_framework(s_name):
            return ctypes.CDLL(
                f"/System/Library/Frameworks/{s_name}.framework/{s_name}"
            )

        def ff_bind(w_library, s_name, cls_result, *vcls_arg):
            f_function = getattr(w_library, s_name)
            f_function.restype = cls_result
            f_function.argtypes = vcls_arg
            return f_function

        w_cf, w_io, w_cg = map(
            fw_framework, ("CoreFoundation", "ImageIO", "CoreGraphics")
        )
        cls_ptr, cls_size = ctypes.c_void_p, ctypes.c_size_t
        self.f_release = ff_bind(w_cf, "CFRelease", None, cls_ptr)
        self.fp_data = ff_bind(
            w_cf, "CFDataCreate", cls_ptr,
            cls_ptr, ctypes.c_char_p, ctypes.c_long,
        )
        self.fp_number = ff_bind(
            w_cf, "CFNumberCreate", cls_ptr, cls_ptr, ctypes.c_int, cls_ptr
        )
        self.fb_number_value = ff_bind(
            w_cf, "CFNumberGetValue", ctypes.c_bool,
            cls_ptr, ctypes.c_int, cls_ptr,
        )
        self.fp_dictionary = ff_bind(
            w_cf, "CFDictionaryCreateMutable", cls_ptr,
            cls_ptr, ctypes.c_long, cls_ptr, cls_ptr,
        )
        self.f_assign = ff_bind(
            w_cf, "CFDictionarySetValue", None, cls_ptr, cls_ptr, cls_ptr
        )
        self.fp_value = ff_bind(
            w_cf, "CFDictionaryGetValue", cls_ptr, cls_ptr, cls_ptr
        )
        self.fp_source = ff_bind(
            w_io, "CGImageSourceCreateWithData", cls_ptr, cls_ptr, cls_ptr
        )
        self.fp_properties = ff_bind(
            w_io, "CGImageSourceCopyPropertiesAtIndex",
            cls_ptr, cls_ptr, cls_size, cls_ptr,
        )
        self.fp_thumbnail = ff_bind(
            w_io, "CGImageSourceCreateThumbnailAtIndex",
            cls_ptr, cls_ptr, cls_size, cls_ptr,
        )
        self.fc_width = ff_bind(
            w_cg, "CGImageGetWidth", cls_size, cls_ptr
        )
        self.fc_height = ff_bind(
            w_cg, "CGImageGetHeight", cls_size, cls_ptr
        )
        self.fp_rgb = ff_bind(w_cg, "CGColorSpaceCreateDeviceRGB", cls_ptr)
        self.fp_context = ff_bind(
            w_cg, "CGBitmapContextCreate", cls_ptr,
            cls_ptr, cls_size, cls_size, cls_size, cls_size,
            cls_ptr, ctypes.c_uint32,
        )
        self.f_draw = ff_bind(
            w_cg, "CGContextDrawImage", None, cls_ptr, Rectangle, cls_ptr
        )
        self.p_dictionary_keys = ctypes.addressof(
            ctypes.c_byte.in_dll(w_cf, "kCFTypeDictionaryKeyCallBacks")
        )
        self.p_dictionary_values = ctypes.addressof(
            ctypes.c_byte.in_dll(w_cf, "kCFTypeDictionaryValueCallBacks")
        )
        self.p_true = cls_ptr.in_dll(w_cf, "kCFBooleanTrue")
        self.p_width_key = cls_ptr.in_dll(w_io, "kCGImagePropertyPixelWidth")
        self.p_height_key = cls_ptr.in_dll(w_io, "kCGImagePropertyPixelHeight")
        self.p_orientation_key = cls_ptr.in_dll(
            w_io, "kCGImagePropertyOrientation",
        )
        self.p_always_key = cls_ptr.in_dll(
            w_io, "kCGImageSourceCreateThumbnailFromImageAlways"
        )
        self.p_transform_key = cls_ptr.in_dll(
            w_io, "kCGImageSourceCreateThumbnailWithTransform"
        )
        self.p_limit_key = cls_ptr.in_dll(
            w_io, "kCGImageSourceThumbnailMaxPixelSize"
        )

    def _property_number(self, p_properties, p_key):
        p_value = self.fp_value(p_properties, p_key)
        x_number = ctypes.c_int64()
        if p_value:
            self.fb_number_value(
                p_value, CF_NUMBER_INT64, ctypes.byref(x_number)
            )
        return x_number.value

    def _dimensions(self, p_properties):
        c_width = self._property_number(p_properties, self.p_width_key)
        c_height = self._property_number(p_properties, self.p_height_key)
        z_orientation = self._property_number(
            p_properties, self.p_orientation_key,
        )
        if z_orientation in (5, 6, 7, 8):
            return c_height, c_width
        return c_width, c_height

    def _scaled_pixels(self, p_image, fp_retain, c_width, c_height):
        c_thumb_width = self.fc_width(p_image)
        c_thumb_height = self.fc_height(p_image)
        c_short = min(c_thumb_width, c_thumb_height)
        c_long = max(c_thumb_width, c_thumb_height)
        if c_short <= 0 or c_long > THUMBNAIL_LIMIT:
            return None

        c_buffer = c_thumb_width * c_thumb_height * 4
        vy_pixel = ctypes.create_string_buffer(c_buffer)
        p_colorspace = fp_retain(self.fp_rgb())
        if not p_colorspace:
            return None
        p_context = fp_retain(self.fp_context(
            vy_pixel, c_thumb_width, c_thumb_height, 8, c_thumb_width * 4,
            p_colorspace, BITMAP_RGBA_PREMULTIPLIED,
        ))
        if not p_context:
            return None
        self.f_draw(
            p_context, Rectangle(0, 0, c_thumb_width, c_thumb_height), p_image,
        )
        return Raster(
            c_width, c_height, c_thumb_width, c_thumb_height, bytes(vy_pixel),
        )

    def decode(self, vy_data):
        vp_resource = []

        def fp_retain(p_resource):
            if p_resource:
                vp_resource.append(p_resource)
            return p_resource

        try:
            p_buffer = fp_retain(self.fp_data(None, vy_data, len(vy_data)))
            if not p_buffer:
                return None
            p_source = fp_retain(self.fp_source(p_buffer, None))
            if not p_source:
                return None
            p_properties = fp_retain(self.fp_properties(p_source, 0, None))
            if not p_properties:
                return None
            c_width, c_height = self._dimensions(p_properties)
            c_pixel = c_width * c_height
            if min(c_width, c_height) <= 0 or c_pixel > IMAGE_PIXEL_LIMIT:
                return None
            x_maximum = ctypes.c_int64(THUMBNAIL_LIMIT)
            p_limit = fp_retain(
                self.fp_number(None, CF_NUMBER_INT64, ctypes.byref(x_maximum))
            )
            p_options = fp_retain(self.fp_dictionary(
                None, 0, self.p_dictionary_keys, self.p_dictionary_values,
            ))
            if not p_limit or not p_options:
                return None
            self.f_assign(p_options, self.p_limit_key, p_limit)
            self.f_assign(p_options, self.p_always_key, self.p_true)
            self.f_assign(p_options, self.p_transform_key, self.p_true)
            p_image = fp_retain(self.fp_thumbnail(p_source, 0, p_options))
            if not p_image:
                return None
            return self._scaled_pixels(p_image, fp_retain, c_width, c_height)
        finally:
            for p_resource in reversed(vp_resource):
                self.f_release(p_resource)


# @implements s-vc4202
# @tested-by #ut-vr2006
# #im-7ae70eb8
def launch_associated(path):
    path_absolute = os.path.abspath(path)
    if sys.platform == "darwin":
        x_result = subprocess.run(
            ["/usr/bin/open", path_absolute],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE, text=True,
        )
        if x_result.returncode:
            raise OSError(
                x_result.stderr.strip()
                or "The associated application could not open the file."
            )
    else:
        subprocess.Popen(
            ["xdg-open", path_absolute],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )

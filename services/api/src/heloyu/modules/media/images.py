"""Validating and cleaning an uploaded photo (ACC-04 optional photo; SAF-06, DATA-01).

The upload is decoded by Pillow, never trusted by its name or declared type; only JPEG, PNG and WebP are
accepted. The picture is turned upright, scaled to at most 1080 px and re-encoded as WebP. Re-encoding drops
every metadata block (EXIF, including GPS position, XMP, comments), so nothing about where or with what it
was taken survives.
"""

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from heloyu.core.errors import invalid

FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
MAX_SIDE = 1080
MAX_PIXELS = 40_000_000  # refuse "decompression bombs" before decoding them
CONTENT_TYPE = "image/webp"


@dataclass(frozen=True)
class Photo:
    data: bytes
    width: int
    height: int


def prepare_photo(data: bytes, max_bytes: int) -> Photo:
    if not data:
        raise invalid({"photo": ["empty"]})
    if len(data) > max_bytes:
        raise invalid({"photo": ["too_large"]})
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format not in FORMATS:
                raise invalid({"photo": ["unsupported_type"]})
            if probe.width * probe.height > MAX_PIXELS:
                raise invalid({"photo": ["too_many_pixels"]})
            probe.verify()
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            upright = ImageOps.exif_transpose(image)
            picture = upright.convert("RGBA" if upright.mode in ("RGBA", "LA", "P") else "RGB")
            picture.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            picture.save(out, "WEBP", quality=82, method=4)
            return Photo(out.getvalue(), picture.width, picture.height)
    except Image.DecompressionBombError as error:  # Pillow's own guard, for headers far past ours
        raise invalid({"photo": ["too_many_pixels"]}) from error
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as error:
        raise invalid({"photo": ["unreadable"]}) from error

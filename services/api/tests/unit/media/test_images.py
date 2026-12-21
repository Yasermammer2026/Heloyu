"""Photo cleaning: only real JPEG/PNG/WebP, upright, at most 1080 px, no metadata left (SAF-06, DATA-01)."""

import io
import struct
import zlib

import pytest
from PIL import Image

from heloyu.core.errors import AppError
from heloyu.modules.media.images import MAX_SIDE, prepare_photo

LIMIT = 5 * 1024 * 1024


def encoded(image: Image.Image, fmt: str, **options: object) -> bytes:
    out = io.BytesIO()
    image.save(out, fmt, **options)
    return out.getvalue()


def with_gps_and_rotation(width: int, height: int) -> bytes:
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: the camera was turned; display rotated 90° clockwise
    exif[0x010F] = "Phone maker"
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (53.0, 20.0, 0.0)
    gps[3] = "W"
    gps[4] = (6.0, 15.0, 0.0)
    return encoded(Image.new("RGB", (width, height), (200, 80, 40)), "JPEG", exif=exif)


def refused(data: bytes) -> list[str]:
    with pytest.raises(AppError) as caught:
        prepare_photo(data, LIMIT)
    assert caught.value.status_code == 422
    assert caught.value.fields is not None
    return caught.value.fields["photo"]


def test_a_jpeg_is_turned_upright_and_loses_every_metadata_block() -> None:
    photo = prepare_photo(with_gps_and_rotation(400, 200), LIMIT)
    with Image.open(io.BytesIO(photo.data)) as result:
        assert result.format == "WEBP"
        assert result.size == (200, 400) == (photo.width, photo.height)  # rotated upright
        assert not result.getexif()  # no EXIF, so no GPS position or camera
        assert "exif" not in result.info
        assert "xmp" not in result.info


def test_large_pictures_are_scaled_down_keeping_their_shape() -> None:
    photo = prepare_photo(encoded(Image.new("RGB", (3000, 1500)), "PNG"), LIMIT)
    assert (photo.width, photo.height) == (MAX_SIDE, MAX_SIDE // 2)


def test_png_transparency_and_webp_are_accepted() -> None:
    clear = prepare_photo(encoded(Image.new("RGBA", (64, 64), (0, 0, 0, 0)), "PNG"), LIMIT)
    with Image.open(io.BytesIO(clear.data)) as result:
        assert result.mode == "RGBA"
    assert prepare_photo(encoded(Image.new("RGB", (64, 64)), "WEBP"), LIMIT).width == 64


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"", "empty"),
        (encoded(Image.new("RGB", (8, 8)), "GIF"), "unsupported_type"),
        (encoded(Image.new("RGB", (8, 8)), "BMP"), "unsupported_type"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "unreadable"),
        (b"%PDF-1.7 not a picture", "unreadable"),
    ],
)
def test_anything_but_a_real_photo_is_refused(data: bytes, reason: str) -> None:
    assert refused(data) == [reason]


def test_a_truncated_jpeg_is_refused() -> None:
    whole = encoded(Image.new("RGB", (256, 256), (10, 120, 200)), "JPEG")
    assert refused(whole[: len(whole) // 2]) == ["unreadable"]


def test_too_many_bytes_is_refused_before_decoding() -> None:
    with pytest.raises(AppError) as caught:
        prepare_photo(b"\xff" * 101, 100)
    assert caught.value.fields == {"photo": ["too_large"]}


def bomb(width: int, height: int) -> bytes:
    png = bytearray(encoded(Image.new("L", (1, 1)), "PNG"))
    # Claim width x height pixels in the IHDR chunk (with a correct CRC) without the data to match.
    start = 8 + 8  # signature, then the chunk length and type
    header = struct.pack(">II", width, height) + bytes(png[start + 8 : start + 13])
    png[start : start + 13] = header
    png[start + 13 : start + 17] = struct.pack(">I", zlib.crc32(b"IHDR" + header) & 0xFFFFFFFF)
    return bytes(png)


@pytest.mark.parametrize(
    ("width", "height"),
    [(8_000, 8_000), (50_000, 50_000)],  # past our limit; far past Pillow's own
)
def test_a_decompression_bomb_is_refused_from_its_header(width: int, height: int) -> None:
    assert refused(bomb(width, height)) == ["too_many_pixels"]

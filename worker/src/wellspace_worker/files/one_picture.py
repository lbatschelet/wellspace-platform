"""Writes one picture of a project anew, such as a logo. Runs as a process of its own, like photos.

Unlike photos of participants it was chosen by an owner: faces stay, and so does what is see-through.
"""

from contextlib import suppress
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

from wellspace_worker.files.alone import UnusableError, start

MOST_PIXELS = 60_000_000
LONGEST = 1600
QUALITY = 88


def rewrite(source: Path, target: Path) -> None:
    """Only the pixels go over: no place, no time, no device, no comment."""
    try:
        picture = _read(source)
    except (OSError, SyntaxError, ValueError) as error:
        raise UnusableError(f"{type(error).__name__}: {error}") from error
    part = target.with_suffix(".part")
    part.write_bytes(min(_packed(picture, exact=True), _packed(picture, exact=False), key=len))
    part.replace(target)


def _read(source: Path) -> Image.Image:
    with Image.open(source, formats=["JPEG", "PNG", "WEBP"]) as picture:
        if picture.width * picture.height > MOST_PIXELS:
            raise ValueError("The picture is too large")
        # The hidden data also says which side is up, and what the colours mean.
        upright = _ordinary_colours(ImageOps.exif_transpose(picture))
    upright.thumbnail((LONGEST, LONGEST))
    plain = Image.new(upright.mode, upright.size)
    plain.paste(upright)
    return plain


def _ordinary_colours(picture: Image.Image) -> Image.Image:
    """In sRGB, which every browser shows the same way."""
    plain = picture.convert("RGBA")
    profile = picture.info.get("icc_profile")
    if profile:
        # Without a profile that fits, such as those for print, the colours are taken as they are.
        with suppress(OSError, ImageCms.PyCMSError):
            theirs, ours = ImageCms.ImageCmsProfile(BytesIO(profile)), ImageCms.createProfile("sRGB")
            return ImageCms.profileToProfile(plain, theirs, ours) or plain
    return plain


def _packed(picture: Image.Image, *, exact: bool) -> bytes:
    """Exact is smaller for flat logos, and the other for photographs."""
    copy = BytesIO()
    picture.save(copy, "WEBP", lossless=exact, quality=QUALITY)
    return copy.getvalue()


if __name__ == "__main__":
    start(rewrite)

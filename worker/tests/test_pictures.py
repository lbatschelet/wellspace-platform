"""Pictures that a project shows, such as logos, are written anew as well."""

import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageCms

from tests.test_files import portrait
from wellspace_worker.files import alone, command, one_picture
from wellspace_worker.jobs import Limits, run_alone

HALF_THERE = (10, 200, 30, 128)


def rewritten(tmp_path: Path, picture: Image.Image, kind: str = "PNG", **hidden: Any) -> Image.Image:
    source, target = tmp_path / "in", tmp_path / "out.webp"
    picture.save(source, kind, **hidden)
    one_picture.rewrite(source, target)
    assert not target.with_suffix(".part").exists()
    with Image.open(target) as copy:
        copy.load()
        assert copy.format == "WEBP"
        return copy


@pytest.mark.promise("K17")
@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_nothing_hidden_survives(tmp_path: Path, kind: str) -> None:
    exif = Image.Exif()
    exif[0x010F] = "SecretPhone"
    picture = Image.new("RGB", (60, 40), (10, 200, 30))
    hidden = {"exif": exif, "icc_profile": b"SecretProfile"}
    copy = rewritten(tmp_path, picture, kind, **hidden)
    assert b"SecretPhone" in (tmp_path / "in").read_bytes()
    assert b"Secret" not in (tmp_path / "out.webp").read_bytes()
    assert not {"exif", "icc_profile", "xmp"} & copy.info.keys()
    assert np.allclose(np.array(copy.convert("RGB")), (10, 200, 30), atol=4)


@pytest.mark.parametrize("kind", ["PNG", "WEBP"])
def test_a_logo_stays_exact_and_see_through(tmp_path: Path, kind: str) -> None:
    logo = Image.new("RGBA", (60, 40), HALF_THERE)
    logo.paste((0, 0, 0, 0), (0, 0, 30, 40))
    copy = rewritten(tmp_path, logo, kind, lossless=True)
    assert (copy.mode, copy.size) == ("RGBA", (60, 40))
    assert copy.getpixel((45, 20)) == HALF_THERE
    pixel = copy.getpixel((5, 20))
    assert isinstance(pixel, tuple)
    assert pixel[3] == 0


@pytest.mark.parametrize("mode", ["P", "RGB"])
def test_a_logo_in_which_one_colour_is_a_hole_keeps_it(tmp_path: Path, mode: str) -> None:
    logo = Image.new("P", (20, 20), 0)
    logo.putpalette([255, 0, 0, 0, 0, 255])
    logo.paste(1, (10, 0, 20, 20))
    copy = rewritten(tmp_path, logo.convert(mode), transparency=0 if mode == "P" else (255, 0, 0))
    assert copy.getpixel((15, 5)) == (0, 0, 255, 255)
    hole = copy.getpixel((5, 5))
    assert isinstance(hole, tuple)
    assert hole[3] == 0


def test_a_photograph_gets_small_and_looks_the_same(tmp_path: Path) -> None:
    """The faces stay: an owner chose it, not somebody on the street."""
    scene, _ = portrait(200)
    copy = rewritten(tmp_path, Image.fromarray(scene))
    assert (tmp_path / "out.webp").stat().st_size < (tmp_path / "in").stat().st_size / 5
    assert np.abs(np.array(copy).astype(int) - scene).mean() < 3


@pytest.mark.parametrize(("size", "small"), [((3200, 800), (1600, 400)), ((100, 1601), (100, 1600))])
def test_it_is_at_most_1600_pixels_long(
    tmp_path: Path, size: tuple[int, int], small: tuple[int, int]
) -> None:
    assert rewritten(tmp_path, Image.new("RGB", size)).size == small


def test_fine_lines_are_mixed_when_it_gets_smaller(tmp_path: Path) -> None:
    lines = np.zeros((40, 3200, 3), np.uint8)
    lines[:, ::2] = 200
    copy = np.array(rewritten(tmp_path, Image.fromarray(lines)))
    assert np.abs(copy[5:15, 100:1500].astype(int) - 100).max() < 40


def test_a_picture_taken_sideways_stands_upright(tmp_path: Path) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6
    assert rewritten(tmp_path, Image.new("RGB", (60, 40)), "JPEG", exif=exif).size == (40, 60)


@pytest.mark.parametrize("mode", ["L", "LA", "1", "CMYK"])
def test_other_kinds_of_colours_become_ordinary_ones(tmp_path: Path, mode: str) -> None:
    kind = "JPEG" if mode == "CMYK" else "PNG"
    copy = rewritten(tmp_path, Image.new("L", (60, 40), 255).convert(mode), kind)
    assert np.array(copy.convert("RGB")).min() > 250


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "P"])
def test_the_colours_mean_what_their_profile_says(tmp_path: Path, mode: str) -> None:
    """In this profile red and blue have changed places."""
    swapped = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    swapped = swapped.replace(b"rXYZ", b"-XYZ").replace(b"bXYZ", b"rXYZ").replace(b"-XYZ", b"bXYZ")
    picture = Image.new("RGB", (60, 40), (250, 0, 0)).convert(mode)
    copy = rewritten(tmp_path, picture, icc_profile=swapped)
    red, green, blue = np.array(copy.convert("RGB"))[5, 5].tolist()
    assert blue > 240
    assert max(red, green) < 15


def test_colours_stay_if_the_profile_is_for_another_kind(tmp_path: Path) -> None:
    """Such as one for print, which says nothing about red, green and blue."""
    other = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB")).tobytes()
    copy = rewritten(tmp_path, Image.new("RGB", (60, 40), (250, 0, 0)), icc_profile=other)
    assert np.allclose(np.array(copy.convert("RGB")), (250, 0, 0), atol=4)


@pytest.mark.promise("K4", "K17")
@pytest.mark.parametrize("trouble", ["text", "gif", "half", "huge"])
def test_what_is_no_picture_is_refused(tmp_path: Path, trouble: str, monkeypatch: pytest.MonkeyPatch) -> None:
    source, target = tmp_path / "in", tmp_path / "out.webp"
    Image.new("RGB", (60, 40)).save(source, "GIF" if trouble == "gif" else "PNG")
    if trouble == "text":
        source.write_text("<svg onload=alert(1)>")
    if trouble == "half":
        Image.fromarray(portrait(60)[0]).save(source, "JPEG")
        source.write_bytes(source.read_bytes()[:-3000])
    if trouble == "huge":
        monkeypatch.setattr(one_picture, "MOST_PIXELS", 60 * 40 - 1)
    with pytest.raises(alone.UnusableError, match=re.compile(r"^\w+: .+", re.DOTALL)):
        one_picture.rewrite(source, target)
    assert not target.exists()


def test_a_picture_of_exactly_the_most_pixels_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(one_picture, "MOST_PIXELS", 60 * 40)
    rewritten(tmp_path, Image.new("RGB", (60, 40)))


@pytest.mark.promise("K7", "K17")
def test_the_helper_cleans_pictures_as_well(tmp_path: Path) -> None:
    """For real, with a process of its own."""
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    Image.new("RGBA", (60, 40), HALF_THERE).save(incoming / "logo.picture", "PNG")
    command.main([str(tmp_path), "--once"])
    assert [path.name for path in (tmp_path / "cleaned").iterdir()] == ["logo.webp"]


def test_a_phone_picture_fits_into_the_memory_it_gets(tmp_path: Path) -> None:
    """48 million pixels, as the newest phones take them, with the limits of the real helper."""
    source, target = tmp_path / "in", tmp_path / "out.webp"
    Image.new("RGB", (8064, 6048), (90, 120, 200)).save(source, "JPEG")
    module = "wellspace_worker.files.one_picture"
    limits = Limits(2500, 60)
    assert run_alone(module, source, target, limits=limits) == 0
    assert target.exists()

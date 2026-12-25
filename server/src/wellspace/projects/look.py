"""How a project looks to participants."""

from dataclasses import dataclass

from wellspace.common.errors import Problem, RefusedError

READABLE = 4.5
"""The contrast that text needs, by the international rules for accessible pages (WCAG AA)."""


DARKEST = 0.04045


@dataclass(frozen=True, slots=True)
class Look:
    """Colours as #rrggbb. `slanted` is the beginning of the project's name, or empty."""

    slanted: str
    field: str
    on_field: str


def contrast(one: str, other: str) -> float:
    """From 1, the same colour, to 21, black on white."""
    dark, light = sorted((_brightness(one), _brightness(other)))
    return (light + 0.05) / (dark + 0.05)


def check(look: Look, name: str) -> None:
    problems = []
    if contrast(look.field, look.on_field) < READABLE:
        text = "Text in these colours is too hard to read. Choose colours that differ more in brightness."
        problems.append(Problem("too_little_contrast", text, "look.field"))
    if not name.startswith(look.slanted) or name == look.slanted:
        text = "The slanted part has to be the beginning of the project's name, not all of it."
        problems.append(Problem("not_the_beginning", text, "look.slanted"))
    if problems:
        raise RefusedError(problems)


def _brightness(colour: str) -> float:
    red, green, blue = (_linear(int(colour[at : at + 2], 16) / 255) for at in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _linear(share: float) -> float:
    """The definition of sRGB: a straight line for the darkest colours, a curve for the rest."""
    return share / 12.92 if share <= DARKEST else ((share + 0.055) / 1.055) ** 2.4

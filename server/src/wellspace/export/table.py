"""Writing CSV files that Excel, R and Python all read the same way."""

import csv
import io
from collections.abc import Iterable

from wellspace.questiontypes.contract import Cell

# Excel runs a cell that starts like this as a formula, also with the wide signs of East Asian keyboards.
# A leading apostrophe stops it.
_RISKY = ("=", "+", "-", "@", "\t", "\r", "\uff1d", "\uff0b", "\uff0d", "\uff20")


def _safe(cell: Cell) -> Cell:
    if isinstance(cell, str) and cell.startswith(_RISKY):
        return f"'{cell}"
    if isinstance(cell, float) and cell.is_integer():
        return int(cell)
    return cell


def write(columns: list[str], rows: Iterable[list[Cell]]) -> bytes:
    """UTF-8 with the mark that Excel needs to recognise it."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(columns)
    writer.writerows([_safe(cell) for cell in row] for row in rows)
    return buffer.getvalue().encode("utf-8-sig")

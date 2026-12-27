"""All that the rest of the server may use of the files. Promises: contracts/modules.yaml, K."""

from wellspace.files.kept import Stored, collect_results, locate, of, remove, remove_again, removed
from wellspace.files.models import Kind
from wellspace.files.pictures import (
    Picture,
    add_picture,
    locate_picture,
    picture,
    ready_pictures,
    unlock_picture,
)
from wellspace.files.services import Purpose, claim, erase, forget, receive, sweep

__all__ = [
    "Kind",
    "Picture",
    "Purpose",
    "Stored",
    "add_picture",
    "claim",
    "collect_results",
    "erase",
    "forget",
    "locate",
    "locate_picture",
    "of",
    "picture",
    "ready_pictures",
    "receive",
    "remove",
    "remove_again",
    "removed",
    "sweep",
    "unlock_picture",
]

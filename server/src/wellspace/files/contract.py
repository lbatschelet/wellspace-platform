"""All that the rest of the server may use of the files. Promises: contracts/modules.yaml, K."""

from wellspace.files.kept import Stored, collect_results, locate, of, remove, remove_again, removed
from wellspace.files.models import Kind
from wellspace.files.services import Purpose, claim, erase, forget, receive, sweep

__all__ = [
    "Kind",
    "Purpose",
    "Stored",
    "claim",
    "collect_results",
    "erase",
    "forget",
    "locate",
    "of",
    "receive",
    "remove",
    "remove_again",
    "removed",
    "sweep",
]

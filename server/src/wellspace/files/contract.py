"""All that the rest of the server may use of the files. Promises: contracts/modules.yaml, K."""

from wellspace.files.models import Kind
from wellspace.files.services import Purpose, claim, erase, forget, receive, sweep

__all__ = ["Kind", "Purpose", "claim", "erase", "forget", "receive", "sweep"]

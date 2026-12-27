"""All that the rest of the server may use of the reports. Promises: contracts/modules.yaml, M."""

from wellspace.reports.services import (
    Details,
    NewReport,
    Report,
    delete,
    everything,
    receive,
    settle,
)

__all__ = ["Details", "NewReport", "Report", "delete", "everything", "receive", "settle"]

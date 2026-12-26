import time
from datetime import timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandParser
from django.db import close_old_connections

from wellspace.config import examples, maintenance
from wellspace.files import contract as files
from wellspace.places import contract as places

HOUR = timedelta(hours=1).total_seconds()


class Command(BaseCommand):
    help = "Takes over finished imports and erases what must not be kept. Runs for ever, or once."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--once", action="store_true")

    def handle(self, *_args: Any, **options: Any) -> None:
        next_cleaning = 0.0
        starting = True
        while True:
            close_old_connections()
            # Every update starts the caretaker anew. Examples also wait for their place.
            if places.collect_results() or starting:
                examples.renew()
                starting = False
            files.collect_results()
            if time.monotonic() >= next_cleaning:
                maintenance.daily()
                next_cleaning = time.monotonic() + HOUR
            if options["once"]:
                return
            time.sleep(2)

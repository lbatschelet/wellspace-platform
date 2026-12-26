import sys
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from wellspace.config import gone


class Command(BaseCommand):
    help = "Lists what people deleted. With --delete-again it reads such a list and deletes what is on it."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--delete-again", action="store_true")

    def handle(self, *_args: Any, **options: Any) -> None:
        if options["delete_again"]:
            gone.delete_again(sys.stdin)
        else:
            self.stdout.writelines(f"{line}\n" for line in gone.written())

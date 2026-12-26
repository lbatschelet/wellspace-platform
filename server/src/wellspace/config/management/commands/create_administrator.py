import getpass
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from wellspace.accounts import contract as accounts
from wellspace.common.errors import RefusedError


class Command(BaseCommand):
    help = "Creates the first account, which can then invite everyone else. Asks for the password."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email")
        parser.add_argument("name")

    def handle(self, *_args: Any, **options: Any) -> None:
        user = accounts.find(options["email"])
        if user is None:
            try:
                user = accounts.create(
                    options["email"], options["name"], getpass.getpass(), can_create_projects=True
                )
            except RefusedError as error:
                raise CommandError(str(error)) from error
        accounts.make_administrator(user)
        self.stdout.write(f"{user.email} is an administrator.")

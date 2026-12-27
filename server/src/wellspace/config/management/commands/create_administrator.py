from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from wellspace.accounts import contract as accounts
from wellspace.web import links


class Command(BaseCommand):
    help = (
        "Creates the first account, which can then invite everyone else. Prints a link for its passkey. "
        "Run it again if an administrator lost theirs."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email")
        parser.add_argument("name")

    def handle(self, *_args: Any, **options: Any) -> None:
        email = options["email"]
        person = accounts.find(email) or accounts.create(email, options["name"], None)
        accounts.make_administrator(person)
        self.stdout.write(f"{person.email} is an administrator. This link works once, for 24 hours:")
        self.stdout.write(links.access(accounts.new_link(person.id).secret))

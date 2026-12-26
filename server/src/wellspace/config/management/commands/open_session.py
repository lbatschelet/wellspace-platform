from datetime import timedelta
from typing import Any

from django.contrib.sessions.backends.db import SessionStore
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.http import HttpRequest

from wellspace.accounts import contract as accounts

LASTS = timedelta(hours=1)


class Command(BaseCommand):
    help = "Signs an account in for one hour and prints the session. For the door of a test server."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email")

    def handle(self, *_args: Any, **options: Any) -> None:
        person = accounts.find(options["email"])
        if person is None:
            raise CommandError("There is no such account.")
        # Whoever holds the key of the door must not reach every project with it.
        if person.is_administrator:
            raise CommandError("Not for administrators.")
        request = HttpRequest()
        request.session = SessionStore()
        accounts.sign_in(request, person)
        request.session.set_expiry(LASTS)
        request.session.save()
        self.stdout.write(str(request.session.session_key))

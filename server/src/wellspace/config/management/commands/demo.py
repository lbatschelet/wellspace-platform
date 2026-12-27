from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from wellspace.accounts import contract as accounts
from wellspace.config.demo_survey import BOUNDARY, document
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys
from wellspace.web import links

EMAIL = "demo@example.org"


class Command(BaseCommand):
    help = "Creates an account with an example survey, for trying things out. Only in development."

    def handle(self, *_args: Any, **_options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Only for development: it prints a way in.")
        user = accounts.find(EMAIL)
        if user is None:
            user = accounts.make_administrator(accounts.create(EMAIL, "Demo", None))
            _survey(user)
        self.stdout.write(f"{settings.PUBLIC_URL}/s/turbinenplatz")
        self.stdout.write(links.access(accounts.new_link(user.id).secret))


def _survey(user: accounts.Person) -> None:
    who = projects.create(user, "Hitze in Zürich")
    place = places.create(who, "Turbinenplatz")
    task = places.PlainTask(kind="plain", boundary=BOUNDARY, height=403, credit="Umriss von Hand gezeichnet")
    places.start_import(who, place.id, task)
    survey = surveys.create(who, "turbinenplatz", document(place.id))
    surveys.publish(who, survey.id, survey.revision)

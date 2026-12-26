from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from wellspace.accounts import contract as accounts
from wellspace.config.demo_survey import BOUNDARY, document
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys

EMAIL = "demo@example.org"
PASSWORD = "wellspace-demo"  # noqa: S105 - only for trying it out


class Command(BaseCommand):
    help = "Creates an account with an example survey, for trying things out. Only in development."

    def handle(self, *_args: Any, **_options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Only for development: the password is public.")
        if accounts.find(EMAIL):
            self.stdout.write("The demo exists already.")
            return
        user = accounts.create(EMAIL, "Demo", PASSWORD, can_create_projects=True)
        accounts.make_administrator(user)
        who = projects.create(user, "Hitze in Zürich")
        place = places.create(who, "Turbinenplatz")
        task = places.PlainTask(
            kind="plain", boundary=BOUNDARY, height=403, credit="Umriss von Hand gezeichnet"
        )
        places.start_import(who, place.id, task)
        survey = surveys.create(who, "turbinenplatz", document(place.id))
        surveys.publish(who, survey.id, survey.revision)
        self.stdout.write(f"{settings.PUBLIC_URL}/s/turbinenplatz\n{settings.PUBLIC_URL}/studio")
        self.stdout.write(f"{EMAIL} / {PASSWORD}")
